from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import joblib
import numpy as np

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.explanation_service import _load_cached_state
from ml.explainability.feature_mapping import (
    aggregate_shap_to_base_features,
    build_transformed_feature_mapping,
)
from ml.explainability.pipeline import run_explainability_pipeline
from ml.explainability.shap_explainer import ModelShapExplainer
from ml.training.pipeline import run_training_pipeline
from tests.test_ml_training import _make_synthetic_feature_records


def _build_trained_fixture(tmp_path: Path) -> tuple[Path, Path, list[dict]]:
    recs = _make_synthetic_feature_records(120, seed=19)
    feat_path = tmp_path / "processed" / "synth" / "features" / "commit_features.jsonl"
    feat_path.parent.mkdir(parents=True, exist_ok=True)
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    models_dir = tmp_path / "artifacts" / "models"
    run_training_pipeline(
        repo_id="synth",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=models_dir,
        random_state=42,
    )
    return models_dir, feat_path, recs


def test_feature_mapping_dimensions_and_additivity_for_all_models(tmp_path: Path) -> None:
    models_dir, _feat_path, recs = _build_trained_fixture(tmp_path)
    cols = json.loads((models_dir / "feature_columns.json").read_text(encoding="utf-8"))[
        "feature_columns"
    ]
    X_bg = np.array(
        [[r["features"]["signal_x1"], r["features"]["nullable_x2"] or np.nan] for r in recs[:30]],
        dtype=np.float64,
    )
    X_eval = np.array(
        [[2.2, np.nan], [-1.2, 3.5]],
        dtype=np.float64,
    )

    for model_name in ("random_forest", "xgboost", "logistic_regression"):
        p_path = models_dir / f"{model_name}_pipeline.joblib"
        if not p_path.exists():
            continue
        pipe = joblib.load(p_path)
        mapping = build_transformed_feature_mapping(pipe, cols)
        # 2 base features + 1 missing indicator (nullable_x2) = 3
        assert len(mapping.transformed_feature_names) == 3
        assert mapping.transformed_feature_names[:2] == cols
        assert mapping.transformed_feature_names[2] == "nullable_x2__is_missing"

        explainer = ModelShapExplainer(
            model_name=model_name,
            pipeline=pipe,
            base_feature_columns=cols,
            background_raw=X_bg,
        )
        res = explainer.explain_matrix(X_eval)
        assert res.shap_values_transformed.shape == (2, 3)
        assert float(np.max(res.additivity_abs_errors)) <= 1e-4

        rolled = aggregate_shap_to_base_features(
            res.shap_values_transformed[0],
            {"signal_x1": 2.2, "nullable_x2": None},
            mapping,
        )
        assert rolled["nullable_x2"]["is_missing"] is True
        assert np.isclose(
            sum(v["shap_value"] for v in rolled.values()),
            float(np.sum(res.shap_values_transformed[0])),
            atol=1e-6,
        )


def test_explainability_pipeline_artifacts_plots_and_reproducibility(tmp_path: Path) -> None:
    models_dir, feat_path, recs = _build_trained_fixture(tmp_path)
    target_sha = recs[5]["commit_sha"]

    out1 = tmp_path / "exp1"
    out2 = tmp_path / "exp2"

    r1 = run_explainability_pipeline(
        repo_id="synth",
        models_dir=models_dir,
        features_jsonl=feat_path,
        output_dir=out1,
        commit_sha=target_sha,
        background_size=30,
        explain_count=35,
        random_state=42,
    )
    r2 = run_explainability_pipeline(
        repo_id="synth",
        models_dir=models_dir,
        features_jsonl=feat_path,
        output_dir=out2,
        commit_sha=target_sha,
        background_size=30,
        explain_count=35,
        random_state=42,
    )

    assert r1["additivity_passed"] is True
    assert r1["commits_explained"] == 35
    assert r1["top_5_features"] == r2["top_5_features"]
    assert r1["requested_commit_explanation"]["commit_sha"] == target_sha

    imp1 = json.loads((out1 / "global_feature_importance.json").read_text(encoding="utf-8"))
    imp2 = json.loads((out2 / "global_feature_importance.json").read_text(encoding="utf-8"))
    assert imp1["primary_ranking"] == imp2["primary_ranking"]

    # Human-readable statements must avoid causal claims and reflect missing values honestly
    local_lines = [
        json.loads(line)
        for line in (out1 / "local_commit_explanations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    assert len(local_lines) == 35
    missing_row = next(r for r in local_lines if r["feature_values"]["nullable_x2"] is None)
    assert "causality" in missing_row["explanation_summary"]["disclaimer"].lower()
    assert missing_row["top_positive_contributors"] or missing_row["top_negative_contributors"]

    plots_dir = out1 / "plots"
    assert (plots_dir / f"shap_global_bar_{r1['primary_model']}.png").exists()
    assert (plots_dir / f"shap_summary_beeswarm_{r1['primary_model']}.png").exists()
    assert any(p.name.startswith("local_waterfall_") for p in plots_dir.iterdir())

    manifest = json.loads((out1 / "explainability_manifest.json").read_text(encoding="utf-8"))
    meta_sha = hashlib.sha256((out1 / "explainability_metadata.json").read_bytes()).hexdigest()
    assert any(a["sha256"] == meta_sha for a in manifest["artifacts"])


def test_explanation_api_endpoint_validation_errors_and_missing_artifacts(tmp_path: Path) -> None:
    models_dir, feat_path, recs = _build_trained_fixture(tmp_path)
    target_sha = recs[12]["commit_sha"]

    _load_cached_state.cache_clear()
    app = create_app()
    custom_settings = Settings(
        data_dir=tmp_path / "processed" / ".." / "empty_parent",
        artifacts_dir=tmp_path / "artifacts",
    )
    # Point processed_data_dir properly via tmp_path
    custom_settings = Settings(
        data_dir=tmp_path,
        artifacts_dir=tmp_path / "artifacts",
    )
    # Create processed/synth/features symlink or expected path
    app.dependency_overrides[get_settings] = lambda: custom_settings
    client = TestClient(app)

    # 1) Invalid commit SHA -> 400
    resp_bad = client.get("/api/v1/explanations/not-a-sha?repo_id=synth")
    assert resp_bad.status_code == 400
    assert resp_bad.json()["error"]["code"] == "invalid_commit_sha"

    # 2) Valid unknown SHA -> 404
    resp_404 = client.get(f"/api/v1/explanations/{'f' * 40}?repo_id=synth")
    assert resp_404.status_code == 404
    assert resp_404.json()["error"]["code"] == "commit_not_found"

    # 3) Valid indexed SHA -> 200 with structured explanation & additivity
    resp_ok = client.get(f"/api/v1/explanations/{target_sha}?repo_id=synth")
    assert resp_ok.status_code == 200
    body = resp_ok.json()
    assert body["commit_sha"] == target_sha
    assert body["additivity_check"]["passed"] is True
    assert set(body["shap_values"].keys()) == {"signal_x1", "nullable_x2"}
    assert "causality" in body["explanation_summary"]["disclaimer"].lower()

    # 4) Missing model artifacts -> 503 without leaking filesystem path
    _load_cached_state.cache_clear()
    missing_settings = Settings(
        data_dir=tmp_path / "missing_data",
        artifacts_dir=tmp_path / "missing_artifacts",
    )
    app.dependency_overrides[get_settings] = lambda: missing_settings
    resp_503 = client.get(f"/api/v1/explanations/{target_sha}?repo_id=synth")
    assert resp_503.status_code == 503
    err_payload = resp_503.json()
    assert err_payload["error"]["code"] == "explainability_artifacts_unavailable"
    assert str(tmp_path) not in json.dumps(err_payload)
    _load_cached_state.cache_clear()
