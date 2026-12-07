from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pytest

from ml.evaluation.metrics import evaluate_predictions, validate_probabilities
from ml.evaluation.threshold_selector import select_validation_threshold
from ml.preprocessing.dataset_prep import (
    compute_training_class_weights,
    prepare_chronological_dataset,
)
from ml.training.pipeline import run_training_pipeline


def _make_synthetic_feature_records(n: int = 80, seed: int = 7) -> list[dict]:
    rng = np.random.default_rng(seed)
    records: list[dict] = []
    base_epoch = 1700000000
    for i in range(n):
        sha = f"{i:040x}"
        # Every 6th record is unknown until final 15%; early records have ~20% positives correlated with x1
        if i >= n - 8:
            lbl = "unknown"
            conf = "none"
        else:
            x_signal = float(rng.normal(0.0, 1.0))
            is_pos = (i % 5 == 0) or (x_signal > 1.35)
            lbl = 1 if is_pos else 0
            conf = "high" if lbl == 1 else "proxy_negative"
        x1 = (2.5 if lbl == 1 else -0.4) + float(rng.normal(0.0, 0.4))
        x2 = float(rng.uniform(0.0, 10.0)) if i % 3 != 0 else None
        # Add equal timestamps on boundary indices around 70%
        ep = base_epoch + ((i // 2) * 3600 if i in (49, 50) else i * 3600)
        records.append(
            {
                "repository_id": "synth",
                "commit_sha": sha,
                "commit_timestamp_epoch": ep,
                "commit_timestamp_utc": f"2024-01-{(i % 28) + 1:02d}T00:00:00+00:00",
                "label": lbl,
                "label_confidence": conf,
                "label_status": "synthetic",
                "label_reason": "test",
                "is_proxy_negative": lbl == 0,
                "eligible_for_supervised_training": lbl in (0, 1),
                "observation_end_date": "2026-01-01T00:00:00+00:00",
                "features": {
                    "signal_x1": round(x1, 6),
                    "nullable_x2": round(x2, 6) if x2 is not None else None,
                    # Deliberately inject leakage key inside features to test exclusion
                    "fixing_commit_shas": 999,
                    "label": 1,
                },
            }
        )
    return records


def test_dataset_prep_exclusion_join_splitting_and_weights() -> None:
    recs = _make_synthetic_feature_records(80)
    labels_by_sha = {
        r["commit_sha"]: {"commit_sha": r["commit_sha"], "label": r["label"]}
        for r in recs
    }
    prepared = prepare_chronological_dataset(
        feature_records=recs,
        labels_by_sha=labels_by_sha,
        train_ratio=0.70,
        val_ratio=0.15,
    )

    assert prepared.unknown_excluded_count == 8
    assert prepared.eligible_count == 72
    assert prepared.feature_columns == ["signal_x1", "nullable_x2"]
    assert "fixing_commit_shas" not in prepared.feature_columns
    assert "label" not in prepared.feature_columns

    # Strict chronological ordering across splits (no equal-timestamp tearing)
    assert max(prepared.train_epochs) < min(prepared.val_epochs)
    assert max(prepared.val_epochs) < min(prepared.test_epochs)

    # Mismatched label raises loudly
    labels_by_sha[recs[0]["commit_sha"]]["label"] = 1 - recs[0]["label"]
    with pytest.raises(ValueError, match="Label mismatch"):
        prepare_chronological_dataset(feature_records=recs, labels_by_sha=labels_by_sha)

    # Class weights computed strictly from y_train
    cw = compute_training_class_weights(np.array([0, 0, 0, 1]))
    assert cw["n_train_pos"] == 1
    assert cw["n_train_neg"] == 3
    assert cw["scale_pos_weight"] == 3.0


def test_preprocessing_fitted_on_training_only() -> None:
    # Make test data have extreme outlier in nullable column; training median must remain unaffected.
    recs = _make_synthetic_feature_records(40)
    # Give test tail extreme values for nullable_x2
    for r in recs[25:]:
        if r["label"] != "unknown":
            r["features"]["nullable_x2"] = 1_000_000.0
    prepared = prepare_chronological_dataset(feature_records=recs)
    from ml.preprocessing.dataset_prep import build_linear_preprocessor

    prep = build_linear_preprocessor()
    prep.fit(prepared.X_train, prepared.y_train)
    imputer_stats = prep.named_steps["imputer"].statistics_
    # Column 1 is nullable_x2; median must come from X_train (< 100), not 1e6 from val/test!
    assert imputer_stats[1] < 100.0


def test_metrics_threshold_and_empty_or_single_class_splits() -> None:
    y_single = np.array([0, 0, 0, 0])
    p_single = np.array([0.1, 0.2, 0.3, 0.4])
    res_single = evaluate_predictions(y_single, p_single, threshold=0.5, split_name="val")
    assert res_single["roc_auc"] is None
    assert res_single["pr_auc"] is None
    assert res_single["reliability_warnings"]

    thr_fb = select_validation_threshold(y_single, p_single)
    assert thr_fb["selected_threshold"] == 0.5

    with pytest.raises(ValueError, match="outside"):
        validate_probabilities(np.array([0.1, 1.2]))

    y_val = np.array([0, 0, 0, 0, 0, 1, 1])
    p_val = np.array([0.05, 0.1, 0.12, 0.15, 0.2, 0.32, 0.45])
    thr_report = select_validation_threshold(y_val, p_val, max_fpr=0.25)
    # Must choose threshold separating positives (~0.25-0.32), NOT blind 0.5 (which yields 0 recall!)
    assert thr_report["selected_threshold"] < 0.5
    assert thr_report["selected_validation_metrics"]["recall"] == 1.0


def test_end_to_end_training_serialization_and_reproducibility(tmp_path: Path) -> None:
    recs = _make_synthetic_feature_records(120, seed=11)
    feat_path = tmp_path / "commit_features.jsonl"
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    out1 = tmp_path / "models1"
    out2 = tmp_path / "models2"

    r1 = run_training_pipeline(
        repo_id="synth",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=out1,
        random_state=42,
    )
    r2 = run_training_pipeline(
        repo_id="synth",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=out2,
        random_state=42,
    )

    assert r1["selected_model"] == r2["selected_model"]
    assert r1["selected_threshold"] == r2["selected_threshold"]
    assert r1["unknown_excluded_count"] == 8

    # Verify saved artifacts exist and serialized pipeline loads identically
    for name in (
        "logistic_regression_pipeline.joblib",
        "random_forest_pipeline.joblib",
        "selected_model_pipeline.joblib",
        "preprocessing_pipeline.joblib",
        "feature_columns.json",
        "training_config.json",
        "model_comparison.json",
        "evaluation_metrics.json",
        "confusion_matrices.json",
        "threshold_selection_report.json",
        "model_metadata.json",
        "training_provenance_manifest.json",
    ):
        assert (out1 / name).exists(), f"Missing expected artifact: {name}"

    m1 = joblib.load(out1 / "selected_model_pipeline.joblib")
    m2 = joblib.load(out2 / "selected_model_pipeline.joblib")
    X_sample = np.array([[2.0, 4.0], [-1.0, np.nan]])
    np.testing.assert_allclose(m1.predict_proba(X_sample), m2.predict_proba(X_sample))

    manifest = json.loads((out1 / "training_provenance_manifest.json").read_text(encoding="utf-8"))
    meta_sha = hashlib.sha256((out1 / "model_metadata.json").read_bytes()).hexdigest()
    assert any(a["sha256"] == meta_sha for a in manifest["artifacts"])
