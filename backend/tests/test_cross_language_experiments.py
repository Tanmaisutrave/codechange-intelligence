from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import numpy as np
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app
from app.ml.cross_language_features import (
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    get_experimental_schema_columns,
)
from app.ml.phase812_experiments import (
    WithinLanguageMedianImputer,
    run_phase812_calibration_analysis,
)
from storage.experimental_registry import ExperimentalModelRegistry

BASELINE_CHECKPOINTS = {
    Path(__file__).resolve().parents[1] / "data" / "raw" / "fastapi" / "commits.jsonl":
        "93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3",
    Path(__file__).resolve().parents[1] / "data" / "processed" / "fastapi" / "commit_labels.jsonl":
        "5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080",
    Path(__file__).resolve().parents[1] / "data" / "processed" / "fastapi" / "features" / "commit_features.jsonl":
        "2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47",
    Path(__file__).resolve().parents[1] / "artifacts" / "models" / "feature_columns.json":
        "ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167",
    Path(__file__).resolve().parents[1] / "artifacts" / "models" / "model_metadata.json":
        "f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c",
    Path(__file__).resolve().parents[1] / "artifacts" / "models" / "selected_model_pipeline.joblib":
        "5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f",
    Path(__file__).resolve().parents[1] / "artifacts" / "explainability" / "global_feature_importance.json":
        "155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc",
}


def test_within_language_imputer_training_only_and_fallback() -> None:
    X_train = np.array(
        [
            [1.0, 10.0],
            [2.0, 20.0],
            [3.0, 30.0],
            [10.0, 100.0],
            [20.0, 200.0],
            [30.0, np.nan],
        ],
        dtype=np.float64,
    )
    train_langs = ["Python", "Python", "Python", "TypeScript", "TypeScript", "TypeScript"]
    imp = WithinLanguageMedianImputer(add_indicator=True).fit_with_languages(
        X_train, train_langs
    )

    assert imp.lang_medians_["Python"][0] == pytest.approx(2.0)
    assert imp.lang_medians_["TypeScript"][0] == pytest.approx(20.0)

    # Test row must receive training median of matching language, and unseen Rust gets global fallback
    X_test = np.array([[np.nan, np.nan], [np.nan, 50.0]], dtype=np.float64)
    out = imp.transform_with_languages(X_test, ["TypeScript", "Rust"])
    assert out.shape == (2, 3)  # 2 base cols + 1 missing indicator col (col 1 had NaN in train)
    assert out[0, 0] == pytest.approx(20.0)
    assert out[1, 0] == pytest.approx(6.5)  # global train median of [1,2,3,10,20,30]


def _make_synthetic_bundle(repo_id: str, lang: str, n: int = 80, seed: int = 1) -> dict:
    rng = np.random.default_rng(seed)
    cols_b = get_experimental_schema_columns(SCHEMA_SET_B_ID)
    cols_c = get_experimental_schema_columns(SCHEMA_SET_C_ID)
    X_c = rng.normal(0.0, 1.0, size=(n, len(cols_c)))
    y = np.array([1 if i % 6 == 0 else 0 for i in range(n)], dtype=np.int64)
    X_c[y == 1, 0] += 2.0
    X_b = X_c[:, : len(cols_b)]
    return {
        "repository_id": repo_id,
        "ecosystem_language": lang,
        "unknown_excluded_count": 5,
        "eligible_count": n,
        "positive_count": int(np.sum(y == 1)),
        "negative_count": int(np.sum(y == 0)),
        "positive_prevalence": float(np.mean(y)),
        "epochs": [1700000000 + i * 3600 for i in range(n)],
        "primary_languages": [lang] * n,
        "matrices": {
            SCHEMA_SET_B_ID: X_b,
            SCHEMA_SET_C_ID: X_c,
        },
        "y": y,
    }


def test_phase812_validation_only_calibration_isolation(tmp_path: Path) -> None:
    bundles = {
        "fastapi": _make_synthetic_bundle("fastapi", "Python", n=90, seed=1),
        "httpx": _make_synthetic_bundle("httpx", "Python", n=70, seed=2),
        "hono": _make_synthetic_bundle("hono", "TypeScript", n=75, seed=3),
    }
    res = run_phase812_calibration_analysis(
        bundles=bundles, calibration_dir=tmp_path / "cal"
    )
    reports = res["calibration_reports"]
    assert len(reports) == 6
    for rep in reports:
        assert rep["fit_split"].endswith("_validation_only")
        assert rep["fit_samples"] < bundles[rep["fit_split"].split("_")[0]]["eligible_count"]
        assert 0.0 <= rep["uncalibrated"]["brier_score"] <= 1.0


def test_cross_language_api_empty_state_and_sanitized_response(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    (artifacts_dir / "models").mkdir(parents=True, exist_ok=True)

    app = create_app()
    test_settings = Settings(artifacts_dir=artifacts_dir, storage_dir=tmp_path / "storage")
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)

    r_empty = client.get("/api/v1/metrics/cross-language")
    assert r_empty.status_code == 200
    body_empty = r_empty.json()
    assert body_empty["available"] is False
    assert body_empty["production_default_model"] == "random_forest"
    assert body_empty["production_threshold"] == 0.70
    assert body_empty["auto_promote_experimental"] is False

    # Populate Phase 8.12 experimental structure
    p812_dir = artifacts_dir / "experiments" / "phase_8_12"
    (p812_dir / "evaluations").mkdir(parents=True, exist_ok=True)
    (p812_dir / "reports").mkdir(parents=True, exist_ok=True)
    (p812_dir / "evaluations" / "phase812_evaluation_summary.json").write_text(
        json.dumps(
            {
                "generated_at_utc": "2026-12-08T00:00:00+00:00",
                "production_model_status": {
                    "repository_id": "fastapi",
                    "production_default_model": "random_forest",
                    "production_threshold": 0.70,
                    "production_feature_schema": "baseline_v1_68",
                    "auto_promote_experimental": False,
                },
                "supported_languages": ["Python", "TypeScript"],
                "parser_capabilities": {"Python": {"parser_name": "python_stdlib_ast", "available": True}},
                "feature_schemas": {"lang_agnostic_v1": {"feature_count": 73, "description": "Agnostic"}},
                "dataset_summary": [],
                "within_repository_comparison": [],
                "missing_feature_ablation": {"evaluations": []},
                "cross_language_transfer_and_loro": {"evaluations": []},
                "per_language_summary": {},
            }
        ),
        encoding="utf-8",
    )
    (p812_dir / "reports" / "baseline_integrity_verification.json").write_text(
        json.dumps({"all_baseline_sha256_preserved": True}), encoding="utf-8"
    )
    ExperimentalModelRegistry(p812_dir).save_entries(
        [
            {
                "model_id": "exp-p812-demo",
                "base_algorithm": "random_forest",
                "training_repositories": ["fastapi"],
                "validation_strategy": "phase_8_12_cross_language",
                "selected_threshold": 0.5,
                "calibration_status": "uncalibrated",
                "is_production_default": False,
                "artifact_path": str(p812_dir / "models" / "exp-p812-demo.joblib"),
                "evaluation_metrics": {"pr_auc": 0.25},
            }
        ]
    )

    r_ok = client.get("/api/v1/metrics/cross-language")
    assert r_ok.status_code == 200
    body_ok = r_ok.json()
    assert body_ok["available"] is True
    assert body_ok["production_threshold"] == 0.70
    assert body_ok["auto_promote_experimental"] is False
    model_entry = body_ok["experimental_registry"]["models"][0]
    assert model_entry["is_production_default"] is False
    assert "artifact_path" not in model_entry
    assert model_entry["artifact_filename"] == "exp-p812-demo.joblib"


def test_production_baseline_sha256_strictly_unchanged() -> None:
    for fp, expected_sha in BASELINE_CHECKPOINTS.items():
        if not fp.exists():
            pytest.skip(f"Checkpoint absent: {fp.name}")
        assert hashlib.sha256(fp.read_bytes()).hexdigest() == expected_sha
