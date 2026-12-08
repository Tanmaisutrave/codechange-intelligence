from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import joblib
import numpy as np

from app.core.config import Settings, get_settings
from app.main import create_app
from app.ml.cross_language_features import (
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    get_experimental_schema_columns,
)
from app.ml.phase812_experiments import _build_sklearn_pipeline
from app.services.explanation_service import clear_explanation_caches
from app.services.metrics_service import _build_cached_metrics_overview
from app.services.prediction_service import (
    _get_prediction_bundle,
    _load_indexed_features_map,
)
from app.services.repository_index_service import (
    _load_indexed_commit_sha_map,
    _load_indexed_commits,
    _load_indexed_feature_shas,
)
from ml.datasets.git_extractor import extract_commits
from ml.training.pipeline import run_training_pipeline
from storage.experimental_registry import ExperimentalModelRegistry
from tests.conftest import git_commit
from tests.test_ml_training import _make_synthetic_feature_records


def _clear_caches() -> None:
    _get_prediction_bundle.cache_clear()
    _load_indexed_features_map.cache_clear()
    _load_indexed_commit_sha_map.cache_clear()
    _load_indexed_commits.cache_clear()
    _load_indexed_feature_shas.cache_clear()
    clear_explanation_caches()
    _build_cached_metrics_overview.cache_clear()


def _create_trained_exp_model(
    models_dir: Path,
    model_id: str,
    schema_id: str,
) -> tuple[Path, str]:
    models_dir.mkdir(parents=True, exist_ok=True)
    cols = get_experimental_schema_columns(schema_id)
    rng = np.random.default_rng(7 if schema_id == SCHEMA_SET_B_ID else 11)
    X = rng.normal(0.0, 1.0, size=(36, len(cols)))
    y = np.array([0, 1] * 18, dtype=int)
    pipe = _build_sklearn_pipeline(
        model_name="random_forest",
        scale_pos_weight=1.0,
        add_indicator=True,
        random_state=42,
    )
    pipe.fit(X, y)
    path = models_dir / f"{model_id}.joblib"
    joblib.dump(pipe, path)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return path, sha


def _setup_workspace(temp_git_repo: Path, tmp_path: Path) -> dict[str, object]:
    _clear_caches()

    # Polyglot commits across Python, TS, Java, Go + docs commit
    (temp_git_repo / "app.py").write_text("def run(x):\n    return x + 1\n", encoding="utf-8")
    (temp_git_repo / "ui.ts").write_text("export function f(a: number) { return a; }\n", encoding="utf-8")
    (temp_git_repo / "Svc.java").write_text("public class Svc { int v() { return 1; } }\n", encoding="utf-8")
    (temp_git_repo / "srv.go").write_text("package main\nfunc ping() int { return 1 }\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: initial polyglot commit", timestamp_iso="2025-01-01T10:00:00Z")

    (temp_git_repo / "app.py").write_text(
        "def run(x):\n    if x < 0:\n        return 0\n    return x + 1\n",
        encoding="utf-8",
    )
    (temp_git_repo / "ui.ts").write_text(
        "export function f(a: number) { if (a > 0) return a; return 0; }\n",
        encoding="utf-8",
    )
    (temp_git_repo / "Svc.java").write_text(
        "public class Svc { int v() { if (true) { return 2; } return 1; } }\n",
        encoding="utf-8",
    )
    (temp_git_repo / "srv.go").write_text(
        "package main\nfunc ping() int { if true { return 2 }\n return 1 }\n",
        encoding="utf-8",
    )
    c2_poly = git_commit(temp_git_repo, "fix: update python ts java go handlers", timestamp_iso="2025-01-02T10:00:00Z")

    (temp_git_repo / "README.md").write_text("# Docs only update\n", encoding="utf-8")
    c3_docs = git_commit(temp_git_repo, "docs: update readme", timestamp_iso="2025-01-03T10:00:00Z")

    data_dir = tmp_path / "data"
    raw_repo = data_dir / "raw" / "poly"
    feat_dir = data_dir / "processed" / "poly" / "features"
    prod_models_dir = tmp_path / "artifacts" / "models"
    storage_dir = tmp_path / "storage"
    raw_repo.mkdir(parents=True, exist_ok=True)
    feat_dir.mkdir(parents=True, exist_ok=True)

    # Clone/copy git working tree under expected repo path data/raw/poly/repo
    shutil.copytree(temp_git_repo, raw_repo / "repo")

    extracted = extract_commits(raw_repo / "repo", repository_id="poly")
    (raw_repo / "commits.jsonl").write_text(
        "\n".join(json.dumps(asdict(c)) for c in extracted) + "\n",
        encoding="utf-8",
    )

    recs = _make_synthetic_feature_records(120, seed=19)
    recs[0]["commit_sha"] = c1
    recs[1]["commit_sha"] = c2_poly
    recs[2]["commit_sha"] = c3_docs
    feat_path = feat_dir / "commit_features.jsonl"
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    run_training_pipeline(
        repo_id="poly",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=prod_models_dir,
        random_state=42,
    )

    settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=storage_dir,
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    return {
        "client": client,
        "settings": settings,
        "c1": c1,
        "c2_poly": c2_poly,
        "c3_docs": c3_docs,
    }


def test_experimental_api_empty_then_populated_predict_and_prod_regression(
    temp_git_repo: Path,
    tmp_path: Path,
) -> None:
    ctx = _setup_workspace(temp_git_repo, tmp_path)
    client: TestClient = ctx["client"]  # type: ignore[assignment]
    settings: Settings = ctx["settings"]  # type: ignore[assignment]
    c2_poly: str = ctx["c2_poly"]  # type: ignore[assignment]
    c3_docs: str = ctx["c3_docs"]  # type: ignore[assignment]

    # 1) Empty registry state returns available=False, auto_promote=False, production threshold 0.70
    r_empty = client.get("/api/v1/experimental/models")
    assert r_empty.status_code == 200
    empty_body = r_empty.json()
    assert empty_body["available"] is False
    assert empty_body["auto_promote_experimental"] is False
    assert empty_body["production_default_model"] == "random_forest"
    assert empty_body["production_threshold"] == 0.70
    assert empty_body["models"] == []
    assert "Java" in empty_body["parser_capabilities"]
    assert "Go" in empty_body["parser_capabilities"]

    # 2) Populate isolated Phase 8.13 registry with Set B & Set C models
    exp_root = settings.artifacts_dir / "experiments" / "phase_8_13"
    models_dir = exp_root / "models"
    p_b, sha_b = _create_trained_exp_model(models_dir, "exp_lang_agnostic_rf", SCHEMA_SET_B_ID)
    p_c, sha_c = _create_trained_exp_model(models_dir, "exp_lang_aware_rf", SCHEMA_SET_C_ID)

    reg = ExperimentalModelRegistry(exp_root)
    reg.save_entries(
        [
            {
                "model_id": "exp_lang_agnostic_rf",
                "model_version": "0.1.0-exp",
                "base_algorithm": "random_forest",
                "feature_schema_version": SCHEMA_SET_B_ID,
                "supported_languages": ["Python", "JavaScript", "TypeScript", "Java", "Go"],
                "training_repositories": ["fastapi", "httpx", "hono", "gson"],
                "selected_threshold": 0.45,
                "calibration_status": "uncalibrated_tree_score",
                "artifact_path": str(p_b),
                "artifact_sha256": sha_b,
                "experimental_status": "experimental_opt_in",
                "is_production_default": False,
            },
            {
                "model_id": "exp_lang_aware_rf",
                "model_version": "0.1.0-exp",
                "base_algorithm": "random_forest",
                "feature_schema_version": SCHEMA_SET_C_ID,
                "supported_languages": ["Python", "JavaScript", "TypeScript", "Java", "Go"],
                "training_repositories": ["fastapi", "httpx", "hono", "gson"],
                "selected_threshold": 0.42,
                "calibration_status": "uncalibrated_tree_score",
                "artifact_path": str(p_c),
                "artifact_sha256": sha_c,
                "experimental_status": "experimental_opt_in",
                "is_production_default": False,
            },
        ]
    )

    # 3) Populated registry must sanitize internal artifact_path
    r_list = client.get("/api/v1/experimental/models")
    assert r_list.status_code == 200
    list_body = r_list.json()
    assert list_body["available"] is True
    assert list_body["auto_promote_experimental"] is False
    assert len(list_body["models"]) == 2
    for m in list_body["models"]:
        assert "artifact_path" not in m
        assert m["is_production_default"] is False
        assert m["experimental_status"] == "experimental_opt_in"

    # 4) Run Set C (lang_aware_v1) prediction on polyglot Python+TS+Java+Go commit
    r_pred_c = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c2_poly,
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_pred_c.status_code == 200
    pred_c = r_pred_c.json()
    assert pred_c["experimental_only"] is True
    assert pred_c["is_production_default"] is False
    assert pred_c["feature_schema_version"] == SCHEMA_SET_C_ID
    assert pred_c["feature_count_used"] == 93
    assert pred_c["language_composition"]["is_mixed_language"] is True
    assert pred_c["parser_coverage"]["parsed_files_count"] == 4
    assert pred_c["inadequate_feature_coverage"] is False
    assert 0.0 <= pred_c["predicted_risk_score"] <= 1.0

    # 5) Run Set B (lang_agnostic_v1) prediction on polyglot commit
    r_pred_b = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c2_poly,
            "experimental_model_id": "exp_lang_agnostic_rf",
            "feature_schema_version": SCHEMA_SET_B_ID,
        },
    )
    assert r_pred_b.status_code == 200
    pred_b = r_pred_b.json()
    assert pred_b["feature_count_used"] == 73
    assert pred_b["parser_coverage"]["structural_parsing_enabled"] is False

    # 6) Docs-only commit preserves 0 AST source files cleanly, while newly added source commit (c1) flags inadequate coverage
    r_docs = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c3_docs,
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_docs.status_code == 200
    docs_body = r_docs.json()
    assert docs_body["language_composition"]["source_code_files"] == 0
    assert docs_body["language_composition"]["docs_config_files"] == 1
    assert docs_body["inadequate_feature_coverage"] is False

    r_init = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": ctx["c1"],
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_init.status_code == 200
    init_body = r_init.json()
    assert init_body["inadequate_feature_coverage"] is True
    assert len(init_body["quality_warnings"]) >= 1

    # 7) Error handling: schema mismatch -> 422, unknown model -> 404, invalid repo -> 400
    r_mismatch = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c2_poly,
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_B_ID,
        },
    )
    assert r_mismatch.status_code == 422

    r_missing = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c2_poly,
            "experimental_model_id": "does_not_exist",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_missing.status_code == 404

    r_bad_repo = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "../bad",
            "commit_sha": c2_poly,
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_bad_repo.status_code == 400

    # 8) Production /api/v1/predict regression: remains completely intact and separate
    r_prod = client.post(
        "/api/v1/predict",
        json={"repository_id": "poly", "commit_sha": c2_poly},
    )
    assert r_prod.status_code == 200
    prod_body = r_prod.json()
    assert 0.0 <= prod_body["risk_probability"] <= 1.0
    assert 0.0 < prod_body["threshold_used"] <= 1.0
    assert prod_body["feature_count_used"] == 2
    assert "experimental_only" not in prod_body

    # 9) Tampered artifact triggers checksum mismatch (503)
    p_c.write_bytes(b"corrupted-model-bytes")
    r_tamper = client.post(
        "/api/v1/experimental/predict",
        json={
            "repository_id": "poly",
            "commit_sha": c2_poly,
            "experimental_model_id": "exp_lang_aware_rf",
            "feature_schema_version": SCHEMA_SET_C_ID,
        },
    )
    assert r_tamper.status_code == 503
