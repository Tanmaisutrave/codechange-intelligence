from __future__ import annotations

import hashlib
from pathlib import Path

import joblib
import numpy as np
import pytest

from app.core.exceptions import AppError
from app.ml.cross_language_features import (
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    get_experimental_schema_columns,
)
from app.ml.multi_language_inference import (
    build_multi_language_inference_features,
    run_experimental_pipeline_prediction,
)
from app.ml.phase812_experiments import _build_sklearn_pipeline
from ml.datasets.git_extractor import extract_commits
from storage.experimental_registry import ExperimentalModelRegistry
from tests.conftest import git_commit


def test_multi_language_inference_builder_mixed_history_and_binary(
    temp_git_repo: Path,
) -> None:
    (temp_git_repo / "Srv.java").write_text(
        "public class Srv { int run() { return 1; } }\n", encoding="utf-8"
    )
    (temp_git_repo / "api.go").write_text(
        "package api\nfunc Ping() int { return 1 }\n", encoding="utf-8"
    )
    c1 = git_commit(temp_git_repo, "feat: init java & go", timestamp_iso="2025-01-01T10:00:00Z")

    (temp_git_repo / "Srv.java").write_text(
        "public class Srv { int run() { if (true) { return 2; } return 1; } }\n",
        encoding="utf-8",
    )
    (temp_git_repo / "api.go").write_text(
        "package api\nfunc Ping() int { return 2 }\n", encoding="utf-8"
    )
    (temp_git_repo / "README.md").write_text("# Docs\n", encoding="utf-8")
    (temp_git_repo / "img.bin").write_bytes(b"\x00\x01\x02")
    c2 = git_commit(temp_git_repo, "fix: update java & go", timestamp_iso="2025-01-02T10:00:00Z")

    # Future commit c3 must be ignored by c2 inference
    (temp_git_repo / "Srv.java").write_text("public class Srv {}\n", encoding="utf-8")
    git_commit(temp_git_repo, "refactor: future edit", timestamp_iso="2025-01-05T10:00:00Z")

    commits_all = extract_commits(temp_git_repo, repository_id="poly")
    target_c2 = next(c for c in commits_all if c.commit_sha == c2)

    # Set C: lang_aware_v1 (93 features)
    res_c = build_multi_language_inference_features(
        target_commit=target_c2,
        commits_history=commits_all,
        repo_dir=temp_git_repo,
        feature_schema_version=SCHEMA_SET_C_ID,
        traces=[
            {
                "szz_status": "accepted",
                "candidate_commit_sha": c1,
                "file_path": "Srv.java",
                "fixing_commit_timestamp_epoch": 1736000000,  # future > c2
            }
        ],
    )
    cols_c = get_experimental_schema_columns(SCHEMA_SET_C_ID)
    assert list(res_c.features.keys()) == cols_c
    assert len(cols_c) == 93
    assert res_c.prior_commits_used == 1
    assert res_c.future_commits_excluded == 1
    assert res_c.features["author_prev_bug_inducing_count"] == 0
    assert res_c.language_composition["is_mixed_language"] is True
    assert res_c.language_composition["binary_files"] == 1
    assert res_c.parser_coverage["parsed_files_count"] == 2  # Srv.java + api.go
    assert res_c.features["struct_function_count_sum"] == 2
    assert res_c.features["struct_class_count_sum"] == 1
    assert res_c.quality_metadata["inadequate_feature_coverage"] is False

    # Set B: lang_agnostic_v1 (73 features)
    res_b = build_multi_language_inference_features(
        target_commit=target_c2,
        commits_history=commits_all,
        repo_dir=temp_git_repo,
        feature_schema_version=SCHEMA_SET_B_ID,
    )
    cols_b = get_experimental_schema_columns(SCHEMA_SET_B_ID)
    assert list(res_b.features.keys()) == cols_b
    assert len(cols_b) == 73
    assert res_b.parser_coverage["structural_parsing_enabled"] is False


def test_experimental_registry_checksum_compatibility_and_prediction(
    temp_git_repo: Path,
    tmp_path: Path,
) -> None:
    (temp_git_repo / "Handler.go").write_text(
        "package handler\nfunc Handle(x int) int { return x }\n", encoding="utf-8"
    )
    git_commit(temp_git_repo, "feat: add go handler", timestamp_iso="2025-01-01T00:00:00Z")
    (temp_git_repo / "Handler.go").write_text(
        "package handler\nfunc Handle(x int) int { if x < 0 { return 0 }\n return x }\n",
        encoding="utf-8",
    )
    c2 = git_commit(temp_git_repo, "fix: guard neg", timestamp_iso="2025-01-02T00:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="go-demo")
    target = next(c for c in commits if c.commit_sha == c2)
    res_c = build_multi_language_inference_features(
        target_commit=target,
        commits_history=commits,
        repo_dir=temp_git_repo,
        feature_schema_version=SCHEMA_SET_C_ID,
    )

    exp_dir = tmp_path / "exp"
    models_dir = exp_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    pipe = _build_sklearn_pipeline(model_name="random_forest", scale_pos_weight=10.0)
    rng = np.random.default_rng(7)
    X_fit = rng.normal(0.0, 1.0, size=(30, 93))
    X_fit[0, 10] = np.nan
    y_fit = np.array([1 if i % 5 == 0 else 0 for i in range(30)], dtype=np.int64)
    pipe.fit(X_fit, y_fit)

    art_path = models_dir / "exp-test-go.joblib"
    joblib.dump(pipe, art_path)
    art_sha = hashlib.sha256(art_path.read_bytes()).hexdigest()

    reg = ExperimentalModelRegistry(exp_dir)
    reg.save_entries(
        [
            {
                "model_id": "exp-test-go",
                "model_version": "0.1.0-exp",
                "base_algorithm": "random_forest",
                "feature_schema_version": SCHEMA_SET_C_ID,
                "supported_languages": ["Python", "JavaScript", "TypeScript", "Java", "Go"],
                "training_repositories": ["synth"],
                "selected_threshold": 0.45,
                "calibration_status": "uncalibrated",
                "experimental_status": "experimental",
                "is_production_default": False,
                "artifact_path": str(art_path),
                "artifact_sha256": art_sha,
            }
        ]
    )

    entry, verified_path = reg.get_model_entry("exp-test-go", expected_schema=SCHEMA_SET_C_ID)
    pred = run_experimental_pipeline_prediction(
        model_entry=entry, artifact_path=verified_path, feature_result=res_c
    )
    assert 0.0 <= pred["predicted_risk_score"] <= 1.0
    assert pred["probability_calibrated"] is False
    assert pred["prediction_threshold"] == 0.45

    # Unknown model rejected
    with pytest.raises(AppError) as e_notfound:
        reg.get_model_entry("missing-model")
    assert e_notfound.value.status_code == 404

    # Incompatible schema rejected
    with pytest.raises(AppError) as e_schema:
        reg.get_model_entry("exp-test-go", expected_schema=SCHEMA_SET_B_ID)
    assert e_schema.value.status_code == 422

    # Tampered checksum rejected
    art_path.write_bytes(b"corrupted joblib bytes")
    with pytest.raises(AppError) as e_sha:
        reg.get_model_entry("exp-test-go", expected_schema=SCHEMA_SET_C_ID)
    assert e_sha.value.code == "artifact_checksum_mismatch"
