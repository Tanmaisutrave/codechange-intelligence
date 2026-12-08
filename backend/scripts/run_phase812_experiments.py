"""CLI to execute Phase 8.12 missingness robustness, cross-language transfer, LORO, calibration, and SHAP."""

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

from app.ml.cross_language_features import (  # noqa: E402
    SCHEMA_SET_A_ID,
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
)
from app.ml.language_detection import SUPPORTED_LANGUAGES  # noqa: E402
from app.ml.language_parsers import ParserRegistry  # noqa: E402
from app.ml.phase812_experiments import (  # noqa: E402
    load_aligned_repo_bundle,
    run_cross_language_transfer_and_loro,
    run_missing_feature_robustness_ablation,
    run_phase812_calibration_analysis,
    run_phase812_shap_stability,
    run_within_repo_feature_set_comparison,
)
from ml.datasets.provenance import compute_sha256  # noqa: E402
from ml.evaluation.cross_repo import (  # noqa: E402
    load_supervised_repo_records,
    run_cross_repository_transfer_eval,
)
from storage.experimental_registry import ExperimentalModelRegistry  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute Phase 8.12 cross-language robustness experiments.")
    parser.add_argument("--models-dir", type=Path, default=ROOT_DIR / "artifacts" / "models")
    parser.add_argument(
        "--exp-root",
        type=Path,
        default=ROOT_DIR / "artifacts" / "experiments" / "phase_8_12",
    )
    parser.add_argument("--sample-shap", type=int, default=250)
    args = parser.parse_args()

    exp_root: Path = args.exp_root
    eval_dir = exp_root / "evaluations"
    cal_dir = exp_root / "calibration"
    shap_dir = exp_root / "explainability"
    models_out = exp_root / "models"
    reports_dir = exp_root / "reports"
    for d in (eval_dir, cal_dir, shap_dir, models_out, reports_dir):
        d.mkdir(parents=True, exist_ok=True)

    baseline_sha_before = {}
    for rel in (
        "artifacts/models/feature_columns.json",
        "artifacts/models/model_metadata.json",
        "artifacts/models/selected_model_pipeline.joblib",
        "artifacts/explainability/global_feature_importance.json",
        "data/raw/fastapi/commits.jsonl",
        "data/processed/fastapi/commit_labels.jsonl",
        "data/processed/fastapi/features/commit_features.jsonl",
    ):
        fp = ROOT_DIR / rel
        if fp.exists():
            baseline_sha_before[rel] = compute_sha256(fp)

    repo_paths = {
        "fastapi": (
            ROOT_DIR / "data" / "processed" / "fastapi" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "fastapi" / "commit_features_cross_lang.jsonl",
        ),
        "httpx": (
            ROOT_DIR / "data" / "evaluation" / "httpx" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "httpx" / "commit_features_cross_lang.jsonl",
        ),
        "hono": (
            ROOT_DIR / "data" / "evaluation" / "hono" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "hono" / "commit_features_cross_lang.jsonl",
        ),
        "click": (
            ROOT_DIR / "data" / "evaluation" / "click" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "click" / "commit_features_cross_lang.jsonl",
        ),
    }

    bundles = {
        repo_id: load_aligned_repo_bundle(
            repo_id=repo_id,
            baseline_features_jsonl=base_p,
            cross_lang_features_jsonl=xl_p,
        )
        for repo_id, (base_p, xl_p) in repo_paths.items()
    }

    print("1/6 Running frozen Phase 8.6 production baseline transfer reference...")
    ext_records = {
        rid: load_supervised_repo_records(repo_id=rid, features_jsonl=repo_paths[rid][0])
        for rid in ("httpx", "hono", "click")
    }
    frozen_baseline = run_cross_repository_transfer_eval(
        models_dir=args.models_dir,
        external_datasets=ext_records,
    )

    print("2/6 Running Step 6 missing-feature robustness ablations (Set A, B, C, D1-D6)...")
    ablation_res = run_missing_feature_robustness_ablation(bundles=bundles)

    print("3/6 Running within-repo temporal feature-set comparisons...")
    within_res = run_within_repo_feature_set_comparison(bundles=bundles)

    print("4/6 Running cross-language transfer & LORO (Py->TS, TS->Py, LORO)...")
    transfer_loro = run_cross_language_transfer_and_loro(
        bundles=bundles,
        models_out_dir=models_out,
    )

    print("5/6 Running validation-only calibration analysis...")
    cal_res = run_phase812_calibration_analysis(bundles=bundles, calibration_dir=cal_dir)

    print("6/6 Running cross-language TreeSHAP stability & shortcut diagnostics...")
    shap_res = run_phase812_shap_stability(bundles=bundles, sample_size=args.sample_shap)

    with ParserRegistry() as preg:
        parser_caps = preg.capability_summary()

    dataset_manifest_path = exp_root / "feature_datasets" / "phase812_datasets_manifest.json"
    dataset_manifest = (
        json.loads(dataset_manifest_path.read_text(encoding="utf-8"))
        if dataset_manifest_path.exists()
        else {}
    )

    # Compute per-language cohort summary cleanly
    per_language_evals: dict[str, list[dict[str, Any]]] = {"Python": [], "TypeScript": []}
    for row in transfer_loro["evaluations"]:
        if row.get("diagnostic_only") or row["model_name"] != "random_forest":
            continue
        tlang = row["target_language"]
        if tlang in per_language_evals:
            per_language_evals[tlang].append(
                {
                    "direction": row["direction"],
                    "schema_id": row["schema_id"],
                    "target_repository": row["target_repository"],
                    "pr_auc": row["metrics"]["pr_auc"],
                    "roc_auc": row["metrics"]["roc_auc"],
                    "recall": row["metrics"]["recall"],
                    "precision": row["metrics"]["precision"],
                    "brier_score": row["metrics"]["brier_score"],
                    "positive_prediction_rate": row["prediction_distribution"]["positive_prediction_rate"],
                    "mean_prob": row["prediction_distribution"]["mean_prob"],
                }
            )

    summary_doc = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "production_model_status": {
            "repository_id": "fastapi",
            "production_default_model": "random_forest",
            "production_threshold": 0.70,
            "production_feature_schema": SCHEMA_SET_A_ID,
            "auto_promote_experimental": False,
        },
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "parser_capabilities": parser_caps,
        "feature_schemas": {
            SCHEMA_SET_A_ID: {"feature_count": 68, "description": "Original Python-AST baseline"},
            SCHEMA_SET_B_ID: {"feature_count": 73, "description": "Language-agnostic commit, diff-hunk, entropy/concentration & history"},
            SCHEMA_SET_C_ID: {"feature_count": 93, "description": "Language-agnostic + unified Python/JS/TS AST structural metrics"},
        },
        "dataset_summary": dataset_manifest.get("repositories", []),
        "frozen_production_transfer": frozen_baseline,
        "within_repository_comparison": within_res,
        "missing_feature_ablation": ablation_res,
        "cross_language_transfer_and_loro": {
            "evaluations": transfer_loro["evaluations"],
        },
        "per_language_summary": per_language_evals,
    }

    (eval_dir / "phase812_evaluation_summary.json").write_text(
        json.dumps(summary_doc, indent=2), encoding="utf-8"
    )
    (eval_dir / "missing_feature_ablation.json").write_text(
        json.dumps(ablation_res, indent=2), encoding="utf-8"
    )
    (cal_dir / "phase812_calibration_summary.json").write_text(
        json.dumps(cal_res, indent=2), encoding="utf-8"
    )
    (shap_dir / "phase812_shap_stability.json").write_text(
        json.dumps(shap_res, indent=2), encoding="utf-8"
    )

    registry = ExperimentalModelRegistry(exp_root)
    reg_doc = registry.save_entries(
        transfer_loro["saved_models"],
        production_default_model="random_forest",
        notes=[
            "Phase 8.12 experimental cross-language models are strictly isolated under artifacts/experiments/phase_8_12/.",
            "Production FastAPI Random Forest (threshold 0.70, 68 features) remains active and unmodified.",
        ],
    )

    # Verify baseline SHA-256 unchanged after execution
    baseline_sha_after = {
        rel: compute_sha256(ROOT_DIR / rel) for rel in baseline_sha_before
    }
    if baseline_sha_before != baseline_sha_after:
        raise RuntimeError("CRITICAL: Baseline artifact SHA-256 changed during Phase 8.12 execution!")

    integrity_doc = {
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "all_baseline_sha256_preserved": True,
        "checksums": baseline_sha_after,
    }
    (reports_dir / "baseline_integrity_verification.json").write_text(
        json.dumps(integrity_doc, indent=2), encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "status": "completed",
                "ablation_runs": len(ablation_res["evaluations"]),
                "transfer_loro_runs": len(transfer_loro["evaluations"]),
                "registered_models": len(reg_doc["models"]),
                "all_baseline_sha256_preserved": True,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
