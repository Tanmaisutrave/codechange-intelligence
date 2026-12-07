"""End-to-end chronological ML training, validation selection, and artifact persistence."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.metadata as md
import json
from pathlib import Path
import platform
from typing import Any, Sequence

import joblib
import numpy as np

from ml.datasets.provenance import compute_sha256, write_provenance_manifest
from ml.evaluation.metrics import evaluate_predictions
from ml.evaluation.threshold_selector import select_validation_threshold
from ml.preprocessing.dataset_prep import (
    EXCLUDED_LEAKAGE_AND_META_FIELDS,
    load_jsonl,
    prepare_chronological_dataset,
)
from ml.training.trainers import (
    ModelSpec,
    build_model_specs,
    check_xgboost_availability,
    evaluate_inner_temporal_cv,
)

TRAINING_PIPELINE_VERSION = "0.1.0"


def _installed_dependency_versions() -> dict[str, str | None]:
    dist_map = {
        d.metadata["Name"].lower(): d.version
        for d in md.distributions()
        if d.metadata.get("Name")
    }
    tracked = ["scikit-learn", "numpy", "scipy", "joblib", "xgboost", "pydantic"]
    return {pkg: dist_map.get(pkg) for pkg in tracked}


def _select_best_model_on_validation(
    model_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Select winning candidate strictly from validation metrics (never test)."""
    trained = [m for m in model_results if m["status"] == "trained"]
    if not trained:
        raise RuntimeError("No candidate models completed training successfully.")

    tie_preference = {"logistic_regression": 3, "random_forest": 2, "xgboost": 1}

    def score_key(m: dict[str, Any]) -> tuple[float, float, float, int]:
        val = m["validation_metrics"]
        pr_auc = float(val["pr_auc"]) if val["pr_auc"] is not None else -1.0
        f1 = float(val["f1_score"])
        brier = float(val["brier_score"])
        return (pr_auc, f1, -brier, tie_preference.get(m["name"], 0))

    return max(trained, key=score_key)


def run_training_pipeline(
    *,
    repo_id: str,
    features_jsonl: Path,
    schema_json: Path | None,
    labels_jsonl: Path | None,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    max_fpr: float = 0.30,
    random_state: int = 42,
    input_manifests: Sequence[Path] = (),
    mirror_manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Train Logistic Regression, Random Forest, and XGBoost on chronological splits."""
    feature_records = load_jsonl(features_jsonl)

    schema_cols: list[str] | None = None
    schema_metadata: list[dict[str, Any]] | None = None
    if schema_json and schema_json.exists():
        schema_doc = json.loads(schema_json.read_text(encoding="utf-8"))
        schema_metadata = schema_doc.get("features")
        if isinstance(schema_metadata, list):
            schema_cols = [str(f["name"]) for f in schema_metadata]

    labels_by_sha: dict[str, dict[str, Any]] | None = None
    if labels_jsonl and labels_jsonl.exists():
        label_rows = load_jsonl(labels_jsonl)
        labels_by_sha = {str(r["commit_sha"]): r for r in label_rows if "commit_sha" in r}

    prepared = prepare_chronological_dataset(
        feature_records=feature_records,
        schema_feature_columns=schema_cols,
        labels_by_sha=labels_by_sha,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
    )

    if prepared.class_weight_info["n_train_pos"] == 0 or prepared.class_weight_info["n_train_neg"] == 0:
        raise ValueError(
            "Training split lacks both positive and negative classes; cannot fit binary classifiers."
        )

    specs = build_model_specs(
        scale_pos_weight=prepared.class_weight_info["scale_pos_weight"],
        random_state=random_state,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    saved_artifact_paths: list[Path] = []
    trained_pipelines: dict[str, Any] = {}
    model_results: list[dict[str, Any]] = []
    threshold_reports: dict[str, Any] = {}
    confusion_matrices: dict[str, Any] = {}
    evaluation_metrics: dict[str, Any] = {}

    for spec in specs:
        if not spec.available or spec.pipeline is None:
            model_results.append(
                {
                    "name": spec.name,
                    "display_name": spec.display_name,
                    "status": "skipped_unavailable",
                    "reason": spec.reason,
                }
            )
            continue

        # Fit strictly on X_train, y_train (preprocessing + classifier).
        spec.pipeline.fit(prepared.X_train, prepared.y_train)
        trained_pipelines[spec.name] = spec.pipeline

        # Compute validation probabilities & tune decision threshold strictly on validation.
        val_probs = spec.pipeline.predict_proba(prepared.X_val)[:, 1]
        thr_report = select_validation_threshold(
            prepared.y_val,
            val_probs,
            max_fpr=max_fpr,
        )
        frozen_threshold = float(thr_report["selected_threshold"])
        val_metrics = evaluate_predictions(
            prepared.y_val,
            val_probs,
            threshold=frozen_threshold,
            split_name="validation",
        )

        # Evaluate on test ONLY after threshold is frozen.
        test_probs = spec.pipeline.predict_proba(prepared.X_test)[:, 1]
        test_metrics = evaluate_predictions(
            prepared.y_test,
            test_probs,
            threshold=frozen_threshold,
            split_name="test",
        )

        # Inner expanding temporal CV within X_train for diagnostic stability.
        inner_cv = evaluate_inner_temporal_cv(
            spec,
            prepared.X_train,
            prepared.y_train,
            n_splits=3,
            scale_pos_weight=prepared.class_weight_info["scale_pos_weight"],
            random_state=random_state,
        )

        model_file = output_dir / f"{spec.name}_pipeline.joblib"
        joblib.dump(spec.pipeline, model_file, compress=3)
        saved_artifact_paths.append(model_file)

        threshold_reports[spec.name] = thr_report
        confusion_matrices[spec.name] = {
            "frozen_threshold": frozen_threshold,
            "validation": val_metrics["confusion_matrix"],
            "test": test_metrics["confusion_matrix"],
        }
        evaluation_metrics[spec.name] = {
            "display_name": spec.display_name,
            "frozen_threshold": frozen_threshold,
            "train_temporal_cv": inner_cv,
            "validation": val_metrics,
            "test": test_metrics,
        }
        model_results.append(
            {
                "name": spec.name,
                "display_name": spec.display_name,
                "status": "trained",
                "artifact_path": str(model_file),
                "hyperparameters": spec.hyperparameters,
                "frozen_threshold": frozen_threshold,
                "train_temporal_cv": inner_cv,
                "validation_metrics": {
                    k: val_metrics[k]
                    for k in (
                        "pr_auc",
                        "roc_auc",
                        "precision",
                        "recall",
                        "f1_score",
                        "accuracy",
                        "false_positive_rate",
                        "brier_score",
                    )
                },
                "test_metrics": {
                    k: test_metrics[k]
                    for k in (
                        "pr_auc",
                        "roc_auc",
                        "precision",
                        "recall",
                        "f1_score",
                        "accuracy",
                        "false_positive_rate",
                        "brier_score",
                    )
                },
            }
        )

    winner = _select_best_model_on_validation(model_results)
    winner_name = winner["name"]
    winner_pipeline = trained_pipelines[winner_name]

    selected_model_file = output_dir / "selected_model_pipeline.joblib"
    joblib.dump(winner_pipeline, selected_model_file, compress=3)
    saved_artifact_paths.append(selected_model_file)

    preprocessor_file = output_dir / "preprocessing_pipeline.joblib"
    joblib.dump(winner_pipeline.named_steps["preprocess"], preprocessor_file, compress=3)
    saved_artifact_paths.append(preprocessor_file)

    dep_versions = _installed_dependency_versions()
    xgb_ok, xgb_ver, xgb_reason = check_xgboost_availability()

    feature_columns_path = output_dir / "feature_columns.json"
    feature_columns_doc = {
        "repository_id": repo_id,
        "feature_count": len(prepared.feature_columns),
        "feature_columns": prepared.feature_columns,
        "excluded_leakage_and_meta_fields": sorted(EXCLUDED_LEAKAGE_AND_META_FIELDS),
        "schema_details": schema_metadata,
    }
    feature_columns_path.write_text(
        json.dumps(feature_columns_doc, indent=2), encoding="utf-8"
    )
    saved_artifact_paths.append(feature_columns_path)

    training_config_path = output_dir / "training_config.json"
    training_config_doc = {
        "pipeline_version": TRAINING_PIPELINE_VERSION,
        "repository_id": repo_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "split_strategy": {
            "type": "chronological_by_author_timestamp_epoch",
            "train_ratio": train_ratio,
            "val_ratio": val_ratio,
            "test_ratio": round(1.0 - train_ratio - val_ratio, 4),
            "equal_timestamp_grouping": True,
        },
        "label_policy": {
            "included_labels": [0, 1],
            "excluded_labels": ["unknown"],
            "total_input_records": prepared.total_input_records,
            "unknown_excluded_count": prepared.unknown_excluded_count,
            "eligible_count": prepared.eligible_count,
        },
        "splits": prepared.split_summaries,
        "class_imbalance_strategy": {
            "training_class_weights": prepared.class_weight_info,
            "smote_applied": False,
            "smote_justification": (
                "SMOTE was not applied because the training split has only "
                f"{prepared.class_weight_info['n_train_pos']} positive commits across a high-dimensional "
                "sparse-AST space; synthetic interpolation across non-AST and AST commits creates "
                "unrealistic samples, so training-only class_weight/scale_pos_weight and validation "
                "threshold tuning are used instead."
            ),
        },
        "threshold_selection_rule": {
            "tuned_strictly_on": "validation",
            "max_fpr_constraint": max_fpr,
            "frozen_before_test_eval": True,
        },
        "xgboost_availability": {
            "available": xgb_ok,
            "version": xgb_ver,
            "reason": xgb_reason,
        },
        "environment": {
            "python_version": platform.python_version(),
            "dependencies": dep_versions,
        },
    }
    training_config_path.write_text(
        json.dumps(training_config_doc, indent=2), encoding="utf-8"
    )
    saved_artifact_paths.append(training_config_path)

    comparison_path = output_dir / "model_comparison.json"
    comparison_doc = {
        "repository_id": repo_id,
        "selection_criterion": "Highest validation PR-AUC, tie-broken by validation F1, lowest validation Brier score, then model simplicity. Test set NEVER used for selection.",
        "selected_model": winner_name,
        "selected_threshold": winner["frozen_threshold"],
        "models": model_results,
    }
    comparison_path.write_text(json.dumps(comparison_doc, indent=2), encoding="utf-8")
    saved_artifact_paths.append(comparison_path)

    eval_metrics_path = output_dir / "evaluation_metrics.json"
    eval_metrics_path.write_text(
        json.dumps(evaluation_metrics, indent=2), encoding="utf-8"
    )
    saved_artifact_paths.append(eval_metrics_path)

    cm_path = output_dir / "confusion_matrices.json"
    cm_path.write_text(json.dumps(confusion_matrices, indent=2), encoding="utf-8")
    saved_artifact_paths.append(cm_path)

    thr_path = output_dir / "threshold_selection_report.json"
    thr_path.write_text(json.dumps(threshold_reports, indent=2), encoding="utf-8")
    saved_artifact_paths.append(thr_path)

    metadata_path = output_dir / "model_metadata.json"
    metadata_doc = {
        "repository_id": repo_id,
        "model_version": TRAINING_PIPELINE_VERSION,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "selected_model_name": winner_name,
        "selected_model_display_name": winner["display_name"],
        "selected_threshold": winner["frozen_threshold"],
        "selected_model_path": str(selected_model_file),
        "preprocessor_path": str(preprocessor_file),
        "feature_columns_path": str(feature_columns_path),
        "feature_count": len(prepared.feature_columns),
        "training_samples": prepared.class_weight_info["n_train"],
        "training_positives": prepared.class_weight_info["n_train_pos"],
        "validation_metrics": winner["validation_metrics"],
        "test_metrics_at_frozen_threshold": winner["test_metrics"],
        "dependencies": dep_versions,
        "notes": [
            "Single-repository model trained on fastapi/fastapi commit history; do not claim cross-repository generalization.",
            "Negatives are 180-day proxy negatives from Refined SZZ labeling.",
        ],
    }
    metadata_path.write_text(json.dumps(metadata_doc, indent=2), encoding="utf-8")
    saved_artifact_paths.append(metadata_path)

    input_refs = [{"role": "features_dataset", "path": str(features_jsonl), "sha256": compute_sha256(features_jsonl)}]
    if labels_jsonl and labels_jsonl.exists():
        input_refs.append({"role": "labels_dataset", "path": str(labels_jsonl), "sha256": compute_sha256(labels_jsonl)})
    if schema_json and schema_json.exists():
        input_refs.append({"role": "feature_schema", "path": str(schema_json), "sha256": compute_sha256(schema_json)})
    for mp in input_manifests:
        if mp.exists():
            input_refs.append({"role": "upstream_manifest", "path": str(mp), "sha256": compute_sha256(mp)})

    manifest_path = output_dir / "training_provenance_manifest.json"
    manifest_params = {
        "pipeline_version": TRAINING_PIPELINE_VERSION,
        "selected_model": winner_name,
        "selected_threshold": winner["frozen_threshold"],
        "feature_count": len(prepared.feature_columns),
        "splits": prepared.split_summaries,
        "unknown_excluded_count": prepared.unknown_excluded_count,
        "dependencies": dep_versions,
        "input_references": input_refs,
    }
    notes = [
        "Chronological 70/15/15 split strictly preserves time ordering and keeps equal-timestamp commits together.",
        "All preprocessing transformations and class weights were fitted on training data only.",
        "Decision thresholds and final model selection were frozen strictly from validation before evaluating test.",
    ]

    write_provenance_manifest(
        manifest_path,
        stage="ml_model_training_and_evaluation",
        repository=repo_id,
        parameters=manifest_params,
        artifacts=saved_artifact_paths,
        notes=notes,
    )
    if mirror_manifest_path is not None:
        write_provenance_manifest(
            mirror_manifest_path,
            stage="ml_model_training_and_evaluation",
            repository=repo_id,
            parameters=manifest_params,
            artifacts=saved_artifact_paths,
            notes=notes,
        )

    return {
        "repository": repo_id,
        "selected_model": winner_name,
        "selected_threshold": winner["frozen_threshold"],
        "feature_count": len(prepared.feature_columns),
        "splits": prepared.split_summaries,
        "unknown_excluded_count": prepared.unknown_excluded_count,
        "models": model_results,
        "output_dir": str(output_dir),
        "manifest_path": str(manifest_path),
    }
