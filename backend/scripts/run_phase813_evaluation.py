"""Phase 8.13 multi-language evaluation & experimental model registration CLI (Py/TS/Java/Go)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.ml.cross_language_features import (  # noqa: E402
    SCHEMA_SET_A_ID,
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    get_experimental_schema_columns,
)
from app.ml.language_detection import SUPPORTED_LANGUAGES  # noqa: E402
from app.ml.language_parsers import ParserRegistry  # noqa: E402
from app.ml.phase812_experiments import (  # noqa: E402
    _build_sklearn_pipeline,
    _extract_variant_matrix,
    _fit_eval_transfer_task,
    _prediction_distribution_stats,
    _train_val_split_indices,
    load_aligned_repo_bundle,
)
from ml.datasets.provenance import compute_sha256  # noqa: E402
from ml.evaluation.cross_repo import evaluate_extended_metrics  # noqa: E402
from ml.evaluation.threshold_selector import select_validation_threshold  # noqa: E402
from ml.preprocessing.dataset_prep import (  # noqa: E402
    compute_training_class_weights,
    prepare_chronological_dataset,
)
from storage.experimental_registry import ExperimentalModelRegistry  # noqa: E402

BASELINE_INTEGRITY_FILES = (
    "artifacts/models/feature_columns.json",
    "artifacts/models/model_metadata.json",
    "artifacts/models/selected_model_pipeline.joblib",
    "artifacts/explainability/global_feature_importance.json",
    "data/raw/fastapi/commits.jsonl",
    "data/processed/fastapi/commit_labels.jsonl",
    "data/processed/fastapi/features/commit_features.jsonl",
)

MIN_POSITIVE_SUFFICIENCY = 10


def _compute_time_range(records: list[dict[str, Any]]) -> dict[str, str]:
    epochs = [int(r["commit_timestamp_epoch"]) for r in records if r.get("commit_timestamp_epoch") is not None]
    if not epochs:
        return {"min_commit_utc": "", "max_commit_utc": ""}
    min_dt = datetime.fromtimestamp(min(epochs), tz=timezone.utc).isoformat()
    max_dt = datetime.fromtimestamp(max(epochs), tz=timezone.utc).isoformat()
    return {"min_commit_utc": min_dt, "max_commit_utc": max_dt}


def _merged_time_range(bundles: list[dict[str, Any]]) -> dict[str, str]:
    mins = [b["training_time_range"]["min_commit_utc"] for b in bundles if b["training_time_range"]["min_commit_utc"]]
    maxs = [b["training_time_range"]["max_commit_utc"] for b in bundles if b["training_time_range"]["max_commit_utc"]]
    return {
        "min_commit_utc": min(mins) if mins else "",
        "max_commit_utc": max(maxs) if maxs else "",
    }


def _repo_coverage_stats(bundle: dict[str, Any]) -> dict[str, Any]:
    xl = bundle["cross_lang_records"]
    n = len(xl)
    parsed_commits = sum(1 for r in xl if (r.get("features", {}).get("struct_parsed_files_count") or 0) > 0)
    parse_errs = sum(1 for r in xl if (r.get("features", {}).get("struct_parse_errors") or 0) > 0)
    unavail = sum(1 for r in xl if (r.get("features", {}).get("struct_parser_unavailable_files") or 0) > 0)
    mixed = sum(1 for r in xl if bool(r.get("is_mixed_language")))
    X_c = bundle["matrices"][SCHEMA_SET_C_ID]
    X_b = bundle["matrices"][SCHEMA_SET_B_ID]
    return {
        "repository_id": bundle["repository_id"],
        "ecosystem_language": bundle["ecosystem_language"],
        "eligible_count": bundle["eligible_count"],
        "positive_count": bundle["positive_count"],
        "negative_count": bundle["negative_count"],
        "unknown_excluded_count": bundle["unknown_excluded_count"],
        "positive_prevalence": bundle["positive_prevalence"],
        "sufficient_for_supervised_eval": bundle["positive_count"] >= MIN_POSITIVE_SUFFICIENCY,
        "commits_with_structural_parse": parsed_commits,
        "structural_parse_commit_ratio": round(parsed_commits / n, 4) if n else 0.0,
        "commits_with_parse_errors": parse_errs,
        "commits_with_parser_unavailable": unavail,
        "mixed_language_commits": mixed,
        "mixed_language_ratio": round(mixed / n, 4) if n else 0.0,
        "mean_missing_rate_lang_agnostic": round(float(np.mean(np.isnan(X_b))), 6),
        "mean_missing_rate_lang_aware": round(float(np.mean(np.isnan(X_c))), 6),
    }


def _evaluate_within_repo(bundle: dict[str, Any]) -> dict[str, Any]:
    repo_id = bundle["repository_id"]
    if bundle["positive_count"] < MIN_POSITIVE_SUFFICIENCY:
        return {
            "repository_id": repo_id,
            "language": bundle["ecosystem_language"],
            "status": "insufficient_positive_labels",
            "positive_count": bundle["positive_count"],
            "eligible_count": bundle["eligible_count"],
            "unknown_excluded_count": bundle["unknown_excluded_count"],
            "results": [],
        }

    prep_a = prepare_chronological_dataset(
        feature_records=bundle["baseline_records"],
        schema_feature_columns=get_experimental_schema_columns(SCHEMA_SET_A_ID),
    )
    n_tr = len(prep_a.y_train)
    n_va = len(prep_a.y_val)
    n_te = len(prep_a.y_test)
    assert n_tr + n_va + n_te == bundle["eligible_count"]

    results: list[dict[str, Any]] = []
    for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
        X_full = bundle["matrices"][sch_id]
        X_tr, y_tr = X_full[:n_tr], bundle["y"][:n_tr]
        X_va, y_va = X_full[n_tr : n_tr + n_va], bundle["y"][n_tr : n_tr + n_va]
        X_te, y_te = X_full[n_tr + n_va :], bundle["y"][n_tr + n_va :]
        cw = compute_training_class_weights(y_tr)

        for mname in ("logistic_regression", "random_forest", "xgboost"):
            pipe = _build_sklearn_pipeline(
                model_name=mname,
                scale_pos_weight=cw["scale_pos_weight"],
            )
            pipe.fit(X_tr, y_tr)
            val_p = pipe.predict_proba(X_va)[:, 1]
            thr = float(select_validation_threshold(y_va, val_p, max_fpr=0.30)["selected_threshold"])
            te_p = pipe.predict_proba(X_te)[:, 1]
            te_metrics = evaluate_extended_metrics(
                y_te,
                te_p,
                threshold=thr,
                split_name=f"within_{repo_id}_{sch_id}_{mname}",
                epochs=bundle["epochs"][n_tr + n_va :],
                unknown_count=bundle["unknown_excluded_count"],
                compute_ci=int(np.sum(y_te == 1)) >= MIN_POSITIVE_SUFFICIENCY,
            )
            results.append(
                {
                    "schema_id": sch_id,
                    "model_name": mname,
                    "frozen_threshold": thr,
                    "test_metrics": te_metrics,
                    "prediction_distribution": _prediction_distribution_stats(te_p, threshold=thr),
                }
            )

    return {
        "repository_id": repo_id,
        "language": bundle["ecosystem_language"],
        "status": "evaluated",
        "positive_count": bundle["positive_count"],
        "eligible_count": bundle["eligible_count"],
        "unknown_excluded_count": bundle["unknown_excluded_count"],
        "splits": prep_a.split_summaries,
        "results": results,
    }


def _train_multilang_pooled_model(
    *,
    train_bundles: list[dict[str, Any]],
    schema_id: str,
    model_path: Path,
    loro_schema_rows: list[dict[str, Any]],
    eval_dataset_ids: list[str],
    random_state: int = 42,
) -> dict[str, Any]:
    """Train a 5-repo / multi-language RF model using strict chronological train/val inside each repo."""
    X_tr_l: list[np.ndarray] = []
    y_tr_l: list[np.ndarray] = []
    X_va_l: list[np.ndarray] = []
    y_va_l: list[np.ndarray] = []
    for b in train_bundles:
        X_mat, _cols = _extract_variant_matrix(b, schema_id=schema_id)
        sp = _train_val_split_indices(len(b["y"]), b["epochs"], train_ratio=0.85)
        X_tr_l.append(X_mat[:sp])
        y_tr_l.append(b["y"][:sp])
        X_va_l.append(X_mat[sp:])
        y_va_l.append(b["y"][sp:])

    X_train = np.vstack(X_tr_l)
    y_train = np.concatenate(y_tr_l)
    X_val = np.vstack(X_va_l)
    y_val = np.concatenate(y_va_l)
    cw = compute_training_class_weights(y_train)

    pipe = _build_sklearn_pipeline(
        model_name="random_forest",
        scale_pos_weight=cw["scale_pos_weight"],
        add_indicator=True,
        random_state=random_state,
    )
    pipe.fit(X_train, y_train)
    val_p = pipe.predict_proba(X_val)[:, 1]
    thr_doc = select_validation_threshold(y_val, val_p, max_fpr=0.30)
    thr = float(thr_doc["selected_threshold"])
    val_metrics = evaluate_extended_metrics(
        y_val,
        val_p,
        threshold=thr,
        split_name=f"pooled_val_{schema_id}",
        repository_count=len(train_bundles),
        compute_ci=int(np.sum(y_val == 1)) >= MIN_POSITIVE_SUFFICIENCY,
    )

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, model_path)

    # Aggregate mean LORO performance across all 5 held-out folds as honest generalization metrics
    loro_pr = [float(r["metrics"]["pr_auc"]) for r in loro_schema_rows if r["metrics"].get("pr_auc") is not None]
    loro_roc = [float(r["metrics"]["roc_auc"]) for r in loro_schema_rows if r["metrics"].get("roc_auc") is not None]
    loro_rec = [float(r["metrics"]["recall"]) for r in loro_schema_rows if r["metrics"].get("recall") is not None]
    loro_prec = [float(r["metrics"]["precision"]) for r in loro_schema_rows if r["metrics"].get("precision") is not None]
    loro_brier = [float(r["metrics"]["brier_score"]) for r in loro_schema_rows if r["metrics"].get("brier_score") is not None]

    return {
        "model_id": model_path.stem,
        "model_version": "0.13.0-exp",
        "base_algorithm": "random_forest",
        "feature_schema_version": schema_id,
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "training_repositories": [b["repository_id"] for b in train_bundles],
        "training_time_range": _merged_time_range(train_bundles),
        "validation_metrics": {
            "selected_threshold": thr,
            "pr_auc": val_metrics.get("pr_auc"),
            "roc_auc": val_metrics.get("roc_auc"),
            "precision": val_metrics.get("precision"),
            "recall": val_metrics.get("recall"),
            "brier_score": val_metrics.get("brier_score"),
        },
        "evaluation_metrics": {
            "evaluation_protocol": "5_repo_4_language_loro_mean",
            "loro_mean_pr_auc": round(float(np.mean(loro_pr)), 4) if loro_pr else None,
            "loro_mean_roc_auc": round(float(np.mean(loro_roc)), 4) if loro_roc else None,
            "loro_mean_recall": round(float(np.mean(loro_rec)), 4) if loro_rec else None,
            "loro_mean_precision": round(float(np.mean(loro_prec)), 4) if loro_prec else None,
            "loro_mean_brier": round(float(np.mean(loro_brier)), 4) if loro_brier else None,
            "per_repo_loro": {
                r["target_repository"]: {
                    "language": r["target_language"],
                    "pr_auc": r["metrics"].get("pr_auc"),
                    "roc_auc": r["metrics"].get("roc_auc"),
                    "recall": r["metrics"].get("recall"),
                    "precision": r["metrics"].get("precision"),
                    "brier_score": r["metrics"].get("brier_score"),
                }
                for r in loro_schema_rows
            },
        },
        "evaluation_dataset_identifiers": eval_dataset_ids,
        "selected_threshold": thr,
        "calibration_status": "uncalibrated",
        "artifact_path": str(model_path),
        "artifact_sha256": compute_sha256(model_path),
        "experimental_status": "experimental_opt_in",
        "is_production_default": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute Phase 8.13 multi-language evaluation & model registration.")
    parser.add_argument(
        "--exp-root",
        type=Path,
        default=ROOT_DIR / "artifacts" / "experiments" / "phase_8_13",
    )
    args = parser.parse_args()

    exp_root: Path = args.exp_root
    eval_dir = exp_root / "evaluations"
    models_out = exp_root / "models"
    reports_dir = exp_root / "reports"
    for d in (eval_dir, models_out, reports_dir):
        d.mkdir(parents=True, exist_ok=True)

    baseline_sha_before = {
        rel: compute_sha256(ROOT_DIR / rel)
        for rel in BASELINE_INTEGRITY_FILES
        if (ROOT_DIR / rel).exists()
    }

    repo_specs = {
        "fastapi": (
            "Python",
            ROOT_DIR / "data" / "processed" / "fastapi" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "fastapi" / "commit_features_cross_lang.jsonl",
        ),
        "httpx": (
            "Python",
            ROOT_DIR / "data" / "evaluation" / "httpx" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "httpx" / "commit_features_cross_lang.jsonl",
        ),
        "hono": (
            "TypeScript",
            ROOT_DIR / "data" / "evaluation" / "hono" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "hono" / "commit_features_cross_lang.jsonl",
        ),
        "gson": (
            "Java",
            ROOT_DIR / "data" / "evaluation" / "phase_8_13" / "gson" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_13" / "gson" / "commit_features_cross_lang.jsonl",
        ),
        "echo": (
            "Go",
            ROOT_DIR / "data" / "evaluation" / "phase_8_13" / "echo" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_13" / "echo" / "commit_features_cross_lang.jsonl",
        ),
        "click": (
            "Python",
            ROOT_DIR / "data" / "evaluation" / "click" / "features" / "commit_features.jsonl",
            ROOT_DIR / "data" / "evaluation" / "phase_8_12" / "click" / "commit_features_cross_lang.jsonl",
        ),
    }

    print("1/5 Loading aligned multi-language repository bundles...", flush=True)
    bundles: dict[str, dict[str, Any]] = {}
    for rid, (eco, base_p, xl_p) in repo_specs.items():
        b = load_aligned_repo_bundle(
            repo_id=rid,
            baseline_features_jsonl=base_p,
            cross_lang_features_jsonl=xl_p,
        )
        b["ecosystem_language"] = eco
        b["training_time_range"] = _compute_time_range(b["cross_lang_records"])
        bundles[rid] = b

    coverage_rows = [_repo_coverage_stats(bundles[rid]) for rid in repo_specs]
    sufficient_ids = [
        rid for rid in ("fastapi", "httpx", "hono", "gson", "echo")
        if bundles[rid]["positive_count"] >= MIN_POSITIVE_SUFFICIENCY
    ]
    print(f"   Sufficient-positive repos (>= {MIN_POSITIVE_SUFFICIENCY} pos): {sufficient_ids}", flush=True)

    print("2/5 Evaluating within-repository temporal splits on Java (gson) & Go (echo)...", flush=True)
    within_repo_rows = [_evaluate_within_repo(bundles[rid]) for rid in ("gson", "echo", "hono", "httpx", "fastapi", "click")]

    print("3/5 Evaluating frozen FastAPI -> external transfer (Py/TS/Java/Go + diagnostic click)...", flush=True)
    frozen_transfer_rows: list[dict[str, Any]] = []
    for target_id in ("httpx", "hono", "gson", "echo", "click"):
        for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            for mname in ("logistic_regression", "random_forest", "xgboost"):
                row = _fit_eval_transfer_task(
                    task_name=f"frozen_fastapi_to_{target_id}",
                    train_bundles=[bundles["fastapi"]],
                    test_bundle=bundles[target_id],
                    schema_id=sch_id,
                    model_name=mname,
                    save_model_path=None,
                )
                row["diagnostic_only"] = bundles[target_id]["positive_count"] < MIN_POSITIVE_SUFFICIENCY
                frozen_transfer_rows.append(row)

    print("4/5 Running 5-repo / 4-language LORO cross-repository generalization...", flush=True)
    loro_rows: list[dict[str, Any]] = []
    loro_registry_entries: list[dict[str, Any]] = []
    save_loro_targets = {"hono", "gson", "echo"}

    for held_out_id in sufficient_ids:
        train_ids = [rid for rid in sufficient_ids if rid != held_out_id]
        train_bundles = [bundles[tid] for tid in train_ids]
        test_b = bundles[held_out_id]
        dir_name = f"loro_excl_{held_out_id}"

        for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            for mname in ("logistic_regression", "random_forest", "xgboost"):
                should_save = (
                    mname == "random_forest"
                    and sch_id in (SCHEMA_SET_B_ID, SCHEMA_SET_C_ID)
                    and held_out_id in save_loro_targets
                )
                save_path = (
                    models_out / f"exp-p813-{dir_name}-{sch_id}-{mname}.joblib"
                    if should_save
                    else None
                )
                row = _fit_eval_transfer_task(
                    task_name=dir_name,
                    train_bundles=train_bundles,
                    test_bundle=test_b,
                    schema_id=sch_id,
                    model_name=mname,
                    save_model_path=save_path,
                )
                loro_rows.append(row)

                if save_path is not None and save_path.exists():
                    sp = _train_val_split_indices(len(np.concatenate([b["y"] for b in train_bundles])), [e for b in train_bundles for e in b["epochs"]])  # metadata summary only
                    loro_registry_entries.append(
                        {
                            "model_id": save_path.stem,
                            "model_version": "0.13.0-exp",
                            "base_algorithm": mname,
                            "feature_schema_version": sch_id,
                            "supported_languages": list(SUPPORTED_LANGUAGES),
                            "training_repositories": train_ids,
                            "training_time_range": _merged_time_range(train_bundles),
                            "validation_metrics": {
                                "selected_threshold": row["frozen_threshold"],
                                "validation_strategy": "per_repo_chronological_tail_15pct_max_fpr_0.30",
                            },
                            "evaluation_metrics": {
                                "held_out_repository": held_out_id,
                                "held_out_language": test_b["ecosystem_language"],
                                **{
                                    k: row["metrics"].get(k)
                                    for k in (
                                        "pr_auc",
                                        "roc_auc",
                                        "precision",
                                        "recall",
                                        "f1_score",
                                        "f05_score",
                                        "brier_score",
                                        "positive_prevalence",
                                    )
                                },
                                "positive_prediction_rate": row["prediction_distribution"]["positive_prediction_rate"],
                                "mean_prob": row["prediction_distribution"]["mean_prob"],
                            },
                            "evaluation_dataset_identifiers": [held_out_id],
                            "selected_threshold": row["frozen_threshold"],
                            "calibration_status": "uncalibrated",
                            "artifact_path": str(save_path),
                            "artifact_sha256": compute_sha256(save_path),
                            "experimental_status": "experimental_opt_in",
                            "is_production_default": False,
                        }
                    )

    print("5/5 Training 5-repo / 4-language pooled RF opt-in inference models (Set B & Set C)...", flush=True)
    pooled_bundles = [bundles[rid] for rid in sufficient_ids]
    pooled_entries: list[dict[str, Any]] = []
    for sch_id in (SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
        loro_rf_rows = [
            r for r in loro_rows if r["schema_id"] == sch_id and r["model_name"] == "random_forest"
        ]
        m_path = models_out / f"exp-p813-multilang_5repo-{sch_id}-random_forest.joblib"
        pooled_entries.append(
            _train_multilang_pooled_model(
                train_bundles=pooled_bundles,
                schema_id=sch_id,
                model_path=m_path,
                loro_schema_rows=loro_rf_rows,
                eval_dataset_ids=list(sufficient_ids),
                random_state=42,
            )
        )

    all_registry_entries = pooled_entries + loro_registry_entries
    registry = ExperimentalModelRegistry(exp_root)
    reg_doc = registry.save_entries(
        all_registry_entries,
        production_default_model="random_forest",
        notes=[
            "Phase 8.13 opt-in experimental multi-language models (Python, JS/TS, Java, Go).",
            "Strictly isolated under artifacts/experiments/phase_8_13/. Never promoted automatically.",
            "Production FastAPI Random Forest (68 features, 83 preprocessed inputs, threshold 0.70) remains active and untouched.",
        ],
    )

    with ParserRegistry() as preg:
        parser_caps = preg.capability_summary()

    # Aggregate per-language RF summary for report clarity
    per_language_summary: dict[str, dict[str, Any]] = {}
    for target_id in sufficient_ids:
        if target_id == "fastapi":
            continue
        lang = bundles[target_id]["ecosystem_language"]
        bucket = per_language_summary.setdefault(lang, {"repositories": [], "frozen_fastapi_rf": {}, "loro_held_out_rf": {}})
        bucket["repositories"].append(target_id)
        for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            fr = next(
                r for r in frozen_transfer_rows
                if r["target_repository"] == target_id and r["schema_id"] == sch_id and r["model_name"] == "random_forest"
            )
            lr = next(
                r for r in loro_rows
                if r["target_repository"] == target_id and r["schema_id"] == sch_id and r["model_name"] == "random_forest"
            )
            bucket["frozen_fastapi_rf"][f"{target_id}:{sch_id}"] = {
                "pr_auc": fr["metrics"]["pr_auc"],
                "roc_auc": fr["metrics"]["roc_auc"],
                "recall": fr["metrics"]["recall"],
                "precision": fr["metrics"]["precision"],
                "brier_score": fr["metrics"]["brier_score"],
                "positive_prediction_rate": fr["prediction_distribution"]["positive_prediction_rate"],
                "mean_prob": fr["prediction_distribution"]["mean_prob"],
            }
            bucket["loro_held_out_rf"][f"{target_id}:{sch_id}"] = {
                "pr_auc": lr["metrics"]["pr_auc"],
                "roc_auc": lr["metrics"]["roc_auc"],
                "recall": lr["metrics"]["recall"],
                "precision": lr["metrics"]["precision"],
                "brier_score": lr["metrics"]["brier_score"],
                "positive_prediction_rate": lr["prediction_distribution"]["positive_prediction_rate"],
                "mean_prob": lr["prediction_distribution"]["mean_prob"],
            }

    eval_summary = {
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
        "dataset_coverage": coverage_rows,
        "sufficient_positive_repositories": sufficient_ids,
        "within_repository_evaluation": within_repo_rows,
        "frozen_fastapi_transfer": frozen_transfer_rows,
        "five_repo_loro_evaluation": loro_rows,
        "per_language_summary": per_language_summary,
    }
    (eval_dir / "phase813_evaluation_summary.json").write_text(
        json.dumps(eval_summary, indent=2), encoding="utf-8"
    )

    baseline_sha_after = {
        rel: compute_sha256(ROOT_DIR / rel) for rel in baseline_sha_before
    }
    if baseline_sha_before != baseline_sha_after:
        raise RuntimeError("CRITICAL: Baseline artifact SHA-256 changed during Phase 8.13 execution!")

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
                "sufficient_repositories": sufficient_ids,
                "frozen_transfer_runs": len(frozen_transfer_rows),
                "loro_runs": len(loro_rows),
                "registered_models": len(reg_doc["models"]),
                "all_baseline_sha256_preserved": True,
            },
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
