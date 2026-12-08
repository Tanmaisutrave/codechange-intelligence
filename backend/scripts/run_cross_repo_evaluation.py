"""CLI to execute Phase 8.11 cross-repository validation, LORO, calibration, drift, and SHAP stability."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.evaluation.cross_repo import (  # noqa: E402
    CANONICAL_FEATURE_COLUMNS,
    load_supervised_repo_records,
    run_calibration_and_threshold_analysis,
    run_cross_repository_transfer_eval,
    run_domain_shift_analysis,
    run_leave_one_repository_out_eval,
    run_shap_stability_analysis,
    run_within_repository_temporal_eval,
)
from storage.experimental_registry import ExperimentalModelRegistry  # noqa: E402


def _strip_local_paths_from_registry_payload(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    sanitized_models = []
    for item in doc.get("models", []):
        row = dict(item)
        raw_path = row.pop("artifact_path", None)
        if isinstance(raw_path, str) and raw_path:
            row["artifact_filename"] = Path(raw_path).name
        sanitized_models.append(row)
    out["models"] = sanitized_models
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 8.11 cross-repository generalization experiments.")
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=ROOT_DIR / "artifacts" / "models",
        help="Read-only production FastAPI model artifacts directory.",
    )
    parser.add_argument(
        "--fastapi-features",
        type=Path,
        default=ROOT_DIR / "data" / "processed" / "fastapi" / "features" / "commit_features.jsonl",
        help="Read-only FastAPI feature dataset path.",
    )
    parser.add_argument(
        "--eval-data-dir",
        type=Path,
        default=ROOT_DIR / "data" / "evaluation",
        help="External evaluation datasets directory.",
    )
    parser.add_argument(
        "--experiments-dir",
        type=Path,
        default=ROOT_DIR / "artifacts" / "experiments",
        help="Output directory for experimental evaluation JSONs and models.",
    )
    parser.add_argument("--sample-shap", type=int, default=250)
    args = parser.parse_args()

    experiments_dir: Path = args.experiments_dir
    experiments_models_dir = experiments_dir / "models"
    experiments_dir.mkdir(parents=True, exist_ok=True)
    experiments_models_dir.mkdir(parents=True, exist_ok=True)

    repo_feature_paths = {
        "fastapi": args.fastapi_features,
        "httpx": args.eval_data_dir / "httpx" / "features" / "commit_features.jsonl",
        "hono": args.eval_data_dir / "hono" / "features" / "commit_features.jsonl",
        "click": args.eval_data_dir / "click" / "features" / "commit_features.jsonl",
    }

    loaded_datasets = {
        repo_id: load_supervised_repo_records(
            repo_id=repo_id,
            features_jsonl=path,
            feature_columns=CANONICAL_FEATURE_COLUMNS,
        )
        for repo_id, path in repo_feature_paths.items()
    }
    external_datasets = {k: v for k, v in loaded_datasets.items() if k != "fastapi"}
    eligible_loro_datasets = {
        repo_id: ds
        for repo_id, ds in loaded_datasets.items()
        if ds["positive_count"] >= 20
    }

    # 1. Strategy A — Within-repository chronological evaluation
    within_repo = [
        run_within_repository_temporal_eval(
            repo_id=repo_id,
            features_jsonl=path,
        )
        for repo_id, path in repo_feature_paths.items()
    ]

    # 2. Strategy C — Frozen FastAPI zero-retrain cross-repo transfer
    frozen_transfer = run_cross_repository_transfer_eval(
        models_dir=args.models_dir,
        external_datasets=external_datasets,
    )

    # 3. Strategy B — Leave-One-Repository-Out (LORO)
    loro_result = run_leave_one_repository_out_eval(
        eligible_datasets=eligible_loro_datasets,
        models_output_dir=experiments_models_dir,
    )

    # 4. Calibration & Threshold Sensitivity
    calibration_sets = {
        k: external_datasets[k] for k in ("httpx", "hono") if k in external_datasets
    }
    calibration_result = run_calibration_and_threshold_analysis(
        models_dir=args.models_dir,
        fastapi_features_jsonl=args.fastapi_features,
        external_datasets=calibration_sets,
        experiments_models_dir=experiments_models_dir,
    )

    # 5. Domain Shift Diagnostics
    domain_shift_result = run_domain_shift_analysis(
        fastapi_features_jsonl=args.fastapi_features,
        external_datasets=external_datasets,
    )

    # 6. SHAP Attribution Stability
    shap_stability_result = run_shap_stability_analysis(
        models_dir=args.models_dir,
        fastapi_features_jsonl=args.fastapi_features,
        datasets=external_datasets,
        sample_size=args.sample_shap,
    )

    # 7. Experimental Model Registry (strictly separate from production)
    prod_meta = json.loads((args.models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    registry_entries: list[dict[str, Any]] = list(loro_result.get("saved_models", []))
    fast_test_cal = calibration_result.get("evaluations", {}).get("fastapi_test", {})
    for cal_art in calibration_result.get("saved_calibrators", []):
        method = str(cal_art["method"])
        cal_metrics = fast_test_cal.get(method, {})
        registry_entries.append(
            {
                "model_id": cal_art["model_id"],
                "base_algorithm": str(prod_meta["selected_model_name"]),
                "training_repositories": [str(prod_meta["repository_id"])],
                "calibration_fit_split": "fastapi_validation_only",
                "held_out_repository": "fastapi_test",
                "trained_at_utc": datetime.now(timezone.utc).isoformat(),
                "feature_schema_version": "phase_8_5_v1_68cols",
                "labeling_methodology": "Refined_SZZ_180d_unknown_excluded",
                "validation_strategy": "post_hoc_calibration_experimental",
                "selected_threshold": float(prod_meta["selected_threshold"]),
                "calibration_status": method,
                "is_production_default": False,
                "artifact_path": cal_art["artifact_path"],
                "artifact_sha256": cal_art["artifact_sha256"],
                "evaluation_metrics": {
                    "brier_score": cal_metrics.get("brier_score"),
                    "mean_abs_bin_error": cal_metrics.get("mean_abs_bin_error"),
                    "mean_predicted_prob": cal_metrics.get("mean_predicted_prob"),
                    "observed_positive_rate": cal_metrics.get("observed_positive_rate"),
                },
            }
        )

    registry = ExperimentalModelRegistry(experiments_dir)
    registry_doc = registry.save_entries(
        registry_entries,
        production_default_model=str(prod_meta["selected_model_name"]),
    )

    cross_repo_summary = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "production_model": {
            "repository_id": prod_meta["repository_id"],
            "selected_model_name": prod_meta["selected_model_name"],
            "selected_threshold": prod_meta["selected_threshold"],
            "calibration_status": "uncalibrated_raw_classifier_scores",
            "is_production_default": True,
        },
        "dataset_cohort": {
            "eligible_supervised": [
                {
                    "repository_id": repo_id,
                    "total_records": ds["total_records"],
                    "eligible_count": ds["eligible_count"],
                    "positive_count": ds["positive_count"],
                    "negative_count": ds["negative_count"],
                    "unknown_excluded_count": ds["unknown_excluded_count"],
                    "positive_prevalence": ds["positive_prevalence"],
                }
                for repo_id, ds in eligible_loro_datasets.items()
            ],
            "sparse_positive_diagnostics_only": [
                {
                    "repository_id": "click",
                    "total_records": loaded_datasets["click"]["total_records"],
                    "eligible_count": loaded_datasets["click"]["eligible_count"],
                    "positive_count": loaded_datasets["click"]["positive_count"],
                    "negative_count": loaded_datasets["click"]["negative_count"],
                    "unknown_excluded_count": loaded_datasets["click"]["unknown_excluded_count"],
                    "positive_prevalence": loaded_datasets["click"]["positive_prevalence"],
                    "exclusion_reason": "Only 2 verified SZZ positives across 3,416 commits; excluded from LORO/within-repo training.",
                }
            ],
            "inference_only_repositories": [
                {
                    "repository_id": "pallets/itsdangerous",
                    "reason": "0 closed issues labeled 'bug' (insufficient bug labels for SZZ ground truth).",
                },
                {
                    "repository_id": "pallets/markupsafe",
                    "reason": "0 closed issues labeled 'bug' (insufficient bug labels for SZZ ground truth).",
                },
                {
                    "repository_id": "octocat/Hello-World",
                    "reason": "3 commits / toy demo history (insufficient Git history).",
                },
            ],
        },
        "within_repository_temporal": within_repo,
        "cross_repository_frozen_transfer": frozen_transfer,
        "leave_one_repository_out": {
            "status": loro_result["status"],
            "eligible_repositories": loro_result["eligible_repositories"],
            "folds": loro_result["folds"],
        },
    }

    (experiments_dir / "cross_repo_evaluation_summary.json").write_text(
        json.dumps(cross_repo_summary, indent=2), encoding="utf-8"
    )
    (experiments_dir / "calibration_analysis.json").write_text(
        json.dumps(calibration_result, indent=2), encoding="utf-8"
    )
    (experiments_dir / "domain_shift_analysis.json").write_text(
        json.dumps(domain_shift_result, indent=2), encoding="utf-8"
    )
    (experiments_dir / "shap_stability_analysis.json").write_text(
        json.dumps(shap_stability_result, indent=2), encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "status": "completed",
                "experiments_dir": "artifacts/experiments",
                "within_repo_evaluated": [
                    f"{r['repository_id']}:{r['status']}" for r in within_repo
                ],
                "loro_folds": len(loro_result.get("folds", [])),
                "experimental_registry_models": len(
                    _strip_local_paths_from_registry_payload(registry_doc)["models"]
                ),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
