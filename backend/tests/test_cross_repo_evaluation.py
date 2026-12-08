from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import numpy as np
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app
from ml.evaluation.cross_repo import (
    CANONICAL_FEATURE_COLUMNS,
    _fit_and_eval_calibrators,
    load_supervised_repo_records,
    run_domain_shift_analysis,
    run_leave_one_repository_out_eval,
    run_shap_stability_analysis,
    run_within_repository_temporal_eval,
)
from ml.training.pipeline import run_training_pipeline
from storage.experimental_registry import ExperimentalModelRegistry

AST_PREFIX = "ast_"
BASELINE_FASTAPI_SHA256 = {
    Path(__file__).resolve().parents[1] / "data" / "raw" / "fastapi" / "commits.jsonl":
        "93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3",
    Path(__file__).resolve().parents[1] / "data" / "processed" / "fastapi" / "commit_labels.jsonl":
        "5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080",
    Path(__file__).resolve().parents[1] / "data" / "processed" / "fastapi" / "features" / "commit_features.jsonl":
        "2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47",
    Path(__file__).resolve().parents[1] / "artifacts" / "models" / "selected_model_pipeline.joblib":
        "5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f",
    Path(__file__).resolve().parents[1] / "artifacts" / "explainability" / "global_feature_importance.json":
        "155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc",
}


def _make_repo_feature_records(
    *,
    repo_id: str,
    n: int = 90,
    seed: int = 11,
    positive_every: int = 5,
    include_python_ast: bool = True,
    unknown_tail: int = 6,
    include_decoy: bool = False,
) -> list[dict]:
    rng = np.random.default_rng(seed)
    records: list[dict] = []
    base_epoch = 1700000000
    for i in range(n):
        is_unknown = i >= (n - unknown_tail)
        is_pos = (not is_unknown) and (positive_every > 0) and (i % positive_every == 1)
        lbl = "unknown" if is_unknown else (1 if is_pos else 0)

        feats: dict[str, float | int | None] = {}
        for col in CANONICAL_FEATURE_COLUMNS:
            if col == "ast_py_files_analyzed":
                feats[col] = 1 if include_python_ast else 0
            elif col == "ast_unsupported_or_new_files":
                feats[col] = 0 if include_python_ast else 2
            elif col.startswith(AST_PREFIX):
                feats[col] = (
                    float(abs(rng.normal(3.0 if is_pos else 1.0, 0.5)))
                    if include_python_ast
                    else None
                )
            elif col in {"total_churn", "lines_added", "files_changed"}:
                feats[col] = float(
                    (50.0 if is_pos else 5.0) + abs(rng.normal(2.0, 1.0))
                )
            else:
                feats[col] = float(
                    (1.5 if is_pos else -0.3) + rng.normal(0.0, 0.4)
                )

        if include_decoy:
            # Explicitly include a future-leakage decoy field inside record JSON (must be excluded)
            feats["future_fix_sha"] = 999

        records.append(
            {
                "repository_id": repo_id,
                "commit_sha": f"{repo_id[:4].encode().hex()}{i:032x}"[:40],
                "commit_timestamp_epoch": base_epoch + i * 3600,
                "commit_timestamp_utc": f"2024-01-{(i % 28) + 1:02d}T00:00:00+00:00",
                "label": lbl,
                "label_confidence": "none" if is_unknown else ("high" if is_pos else "proxy_negative"),
                "label_status": "synthetic",
                "eligible_for_supervised_training": lbl in (0, 1),
                "features": feats,
            }
        )
    return records


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
    return path


def test_load_supervised_repo_records_excludes_unknown_handles_null_ast_and_68_cols(
    tmp_path: Path,
) -> None:
    ts_rows = _make_repo_feature_records(
        repo_id="hono",
        n=60,
        seed=21,
        include_python_ast=False,
        unknown_tail=10,
        include_decoy=True,
    )
    path = _write_jsonl(tmp_path / "hono" / "commit_features.jsonl", ts_rows)
    ds = load_supervised_repo_records(repo_id="hono", features_jsonl=path)

    assert len(ds["feature_columns"]) == 68
    assert "future_fix_sha" not in ds["feature_columns"]
    assert ds["unknown_excluded_count"] == 10
    assert ds["eligible_count"] == 50
    assert ds["positive_count"] + ds["negative_count"] == 50
    assert set(np.unique(ds["y"]).tolist()).issubset({0, 1})
    # AST metric columns for TypeScript repo remain NaN inside raw X before imputer
    ast_idx = ds["feature_columns"].index("ast_max_nesting_depth_max")
    assert np.all(np.isnan(ds["X"][:, ast_idx]))


def test_within_repo_temporal_flags_sparse_positives(tmp_path: Path) -> None:
    sparse_rows = _make_repo_feature_records(
        repo_id="click", n=50, positive_every=20, unknown_tail=4
    )
    path = _write_jsonl(tmp_path / "click" / "commit_features.jsonl", sparse_rows)
    res = run_within_repository_temporal_eval(repo_id="click", features_jsonl=path)
    assert res["status"] == "insufficient_positive_labels"
    assert res["models"] == []


def test_loro_heldout_repo_never_enters_training_or_threshold_selection(
    tmp_path: Path,
) -> None:
    d_a = _write_jsonl(
        tmp_path / "a.jsonl",
        _make_repo_feature_records(repo_id="repo_a", n=90, seed=1, positive_every=4),
    )
    d_b = _write_jsonl(
        tmp_path / "b.jsonl",
        _make_repo_feature_records(repo_id="repo_b", n=90, seed=2, positive_every=4),
    )
    d_c = _write_jsonl(
        tmp_path / "c.jsonl",
        _make_repo_feature_records(repo_id="repo_c", n=70, seed=3, positive_every=5),
    )
    datasets = {
        "repo_a": load_supervised_repo_records(repo_id="repo_a", features_jsonl=d_a),
        "repo_b": load_supervised_repo_records(repo_id="repo_b", features_jsonl=d_b),
        "repo_c": load_supervised_repo_records(repo_id="repo_c", features_jsonl=d_c),
    }

    seen_cw_counts: list[int] = []
    seen_thr_counts: list[int] = []

    from ml.evaluation import cross_repo as _cr

    orig_cw = _cr.compute_training_class_weights
    orig_thr = _cr.select_validation_threshold

    def _spy_cw(y):
        seen_cw_counts.append(len(y))
        return orig_cw(y)

    def _spy_thr(y_val, probs, **kw):
        seen_thr_counts.append(len(y_val))
        return orig_thr(y_val, probs, **kw)

    with (
        patch("ml.evaluation.cross_repo.compute_training_class_weights", side_effect=_spy_cw),
        patch("ml.evaluation.cross_repo.select_validation_threshold", side_effect=_spy_thr),
    ):
        out = run_leave_one_repository_out_eval(
            eligible_datasets=datasets,
            models_output_dir=tmp_path / "exp_models",
        )

    assert out["status"] == "evaluated"
    assert len(out["folds"]) == 3
    assert len(seen_cw_counts) == 3
    assert len(seen_thr_counts) >= 3
    for fold, cw_len in zip(out["folds"], seen_cw_counts):
        held = fold["held_out_repository"]
        assert held not in fold["training_repositories"]
        assert cw_len == fold["train_samples"]
        assert fold["train_samples"] + fold["val_samples"] == sum(
            datasets[r]["eligible_count"] for r in fold["training_repositories"]
        )
    # Registry enforces non-production default and strips paths when requested
    reg = ExperimentalModelRegistry(tmp_path / "exp")
    reg.save_entries(out["saved_models"], production_default_model="random_forest")
    sanitized = reg.load_registry(sanitize_paths=True)
    assert sanitized is not None
    assert sanitized["auto_promote_experimental"] is False
    for m in sanitized["models"]:
        assert m["is_production_default"] is False
        assert "artifact_path" not in m
        assert "artifact_filename" in m


def test_calibration_fits_only_on_validation_split(tmp_path: Path) -> None:
    y_val = np.array([0, 0, 0, 1, 0, 1, 0, 0, 1, 0])
    p_val = np.array([0.1, 0.2, 0.15, 0.85, 0.3, 0.75, 0.05, 0.2, 0.9, 0.1])
    y_test = np.array([0, 1, 0, 1, 0, 0])
    p_test = np.array([0.12, 0.88, 0.22, 0.79, 0.08, 0.14])

    res = _fit_and_eval_calibrators(
        y_val=y_val,
        val_probs=p_val,
        eval_sets={"fastapi_test": (y_test, p_test)},
        models_output_dir=tmp_path / "cal",
        base_model_name="random_forest",
    )
    assert res["fit_split"] == "fastapi_validation_only"
    assert res["fit_samples"] == len(y_val)
    assert res["fit_positives"] == int(np.sum(y_val == 1))
    assert "fastapi_test" in res["evaluations"]
    assert len(res["saved_calibrators"]) == 2


def test_domain_shift_and_shap_stability_outputs(tmp_path: Path) -> None:
    f_rows = _make_repo_feature_records(repo_id="fastapi", n=100, seed=10, include_python_ast=True)
    h_rows = _make_repo_feature_records(repo_id="hono", n=80, seed=12, include_python_ast=False)
    f_path = _write_jsonl(tmp_path / "fast.jsonl", f_rows)
    h_path = _write_jsonl(tmp_path / "hono.jsonl", h_rows)

    models_dir = tmp_path / "models"
    run_training_pipeline(
        repo_id="fastapi",
        features_jsonl=f_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=models_dir,
    )
    ext = {"hono": load_supervised_repo_records(repo_id="hono", features_jsonl=h_path)}

    drift = run_domain_shift_analysis(fastapi_features_jsonl=f_path, external_datasets=ext)
    rep = drift["repositories"][0]
    assert rep["repository_id"] == "hono"
    assert rep["python_ast_coverage_base"] == 1.0
    assert rep["python_ast_coverage_external"] == 0.0
    assert rep["substantial_domain_shift_flagged"] is True

    shap_stab = run_shap_stability_analysis(
        models_dir=models_dir,
        fastapi_features_jsonl=f_path,
        datasets=ext,
        sample_size=30,
    )
    assert len(shap_stab["comparisons"]) == 1
    comp = shap_stab["comparisons"][0]
    assert -1.0 <= comp["spearman_rank_correlation"] <= 1.0
    assert 0 <= comp["top10_overlap_count"] <= 10


def test_cross_repo_api_handles_unavailable_and_sanitized_available(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    (artifacts_dir / "models").mkdir(parents=True, exist_ok=True)

    app = create_app()
    test_settings = Settings(artifacts_dir=artifacts_dir, storage_dir=tmp_path / "storage")
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)

    resp_empty = client.get("/api/v1/metrics/cross-repository")
    assert resp_empty.status_code == 200
    body_empty = resp_empty.json()
    assert body_empty["available"] is False
    assert body_empty["auto_promote_experimental"] is False

    exp_dir = artifacts_dir / "experiments"
    exp_dir.mkdir(parents=True, exist_ok=True)
    (exp_dir / "cross_repo_evaluation_summary.json").write_text(
        json.dumps(
            {
                "generated_at_utc": "2026-12-08T00:00:00+00:00",
                "production_model": {
                    "repository_id": "fastapi",
                    "selected_model_name": "random_forest",
                    "selected_threshold": 0.7,
                    "calibration_status": "uncalibrated",
                    "is_production_default": True,
                },
                "within_repository_temporal": [],
                "cross_repository_frozen_transfer": {"repositories": []},
                "leave_one_repository_out": {"status": "evaluated", "eligible_repositories": [], "folds": []},
            }
        ),
        encoding="utf-8",
    )
    ExperimentalModelRegistry(exp_dir).save_entries(
        [
            {
                "model_id": "exp-loro-demo",
                "base_algorithm": "xgboost",
                "training_repositories": ["fastapi", "httpx"],
                "validation_strategy": "leave_one_repository_out",
                "selected_threshold": 0.6,
                "calibration_status": "uncalibrated",
                "is_production_default": False,
                "artifact_path": str(exp_dir / "models" / "exp-loro-demo.joblib"),
                "evaluation_metrics": {"pr_auc": 0.2},
            }
        ]
    )

    resp_ok = client.get("/api/v1/metrics/cross-repository")
    assert resp_ok.status_code == 200
    body_ok = resp_ok.json()
    assert body_ok["available"] is True
    reg_model = body_ok["experimental_registry"]["models"][0]
    assert reg_model["is_production_default"] is False
    assert "artifact_path" not in reg_model
    assert reg_model["artifact_filename"] == "exp-loro-demo.joblib"


def test_original_fastapi_baseline_artifacts_unmodified() -> None:
    for file_path, expected_sha in BASELINE_FASTAPI_SHA256.items():
        if not file_path.exists():
            pytest.skip(f"Baseline artifact not present on disk: {file_path.name}")
        actual = hashlib.sha256(file_path.read_bytes()).hexdigest()
        assert actual == expected_sha, f"Baseline artifact mutated: {file_path}"
