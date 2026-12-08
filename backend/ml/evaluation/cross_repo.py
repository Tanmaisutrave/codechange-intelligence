"""Cross-repository model validation, calibration, domain-shift, and SHAP stability suite."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
from scipy.stats import ks_2samp, spearmanr
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, fbeta_score, roc_curve
from sklearn.pipeline import Pipeline

from ml.datasets.provenance import compute_sha256, write_provenance_manifest
from ml.evaluation.metrics import evaluate_predictions, validate_probabilities
from ml.evaluation.threshold_selector import select_validation_threshold
from ml.explainability.shap_explainer import ModelShapExplainer
from ml.features.feature_builder import FEATURE_SCHEMA_DEFINITIONS
from ml.preprocessing.dataset_prep import (
    EXCLUDED_LEAKAGE_AND_META_FIELDS,
    _records_to_matrix,
    compute_training_class_weights,
    load_jsonl,
    prepare_chronological_dataset,
)
from ml.training.trainers import build_model_specs

EVALUATION_VERSION = "0.1.0"
CANONICAL_FEATURE_COLUMNS: list[str] = [d["name"] for d in FEATURE_SCHEMA_DEFINITIONS]


def _downsample_roc_curve(
    y_true: np.ndarray, y_prob: np.ndarray, max_points: int = 200
) -> dict[str, list[float]]:
    if int(np.sum(y_true == 1)) == 0 or int(np.sum(y_true == 0)) == 0:
        return {"fpr": [], "tpr": [], "thresholds": []}
    fpr, tpr, thr = roc_curve(y_true, y_prob)
    step = max(1, len(fpr) // max_points)
    return {
        "fpr": [round(float(v), 6) for v in fpr[::step]],
        "tpr": [round(float(v), 6) for v in tpr[::step]],
        "thresholds": [
            round(float(v), 6) if np.isfinite(v) else 1.0 for v in thr[::step]
        ],
    }


def compute_bootstrap_auc_cis(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    n_boot: int = 300,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute stratified bootstrap 95% confidence intervals when N_pos >= 10."""
    y_t = np.asarray(y_true, dtype=np.int64)
    p = validate_probabilities(y_prob)
    pos_idx = np.where(y_t == 1)[0]
    neg_idx = np.where(y_t == 0)[0]
    if len(pos_idx) < 10 or len(neg_idx) < 10:
        return {
            "computed": False,
            "reason": f"Insufficient positive/negative samples for stable bootstrap CI (pos={len(pos_idx)}, neg={len(neg_idx)}; requires >= 10).",
        }

    from sklearn.metrics import average_precision_score, roc_auc_score

    rng = np.random.default_rng(seed)
    roc_vals: list[float] = []
    pr_vals: list[float] = []
    for _ in range(n_boot):
        b_pos = rng.choice(pos_idx, size=len(pos_idx), replace=True)
        b_neg = rng.choice(neg_idx, size=len(neg_idx), replace=True)
        idx = np.concatenate([b_pos, b_neg])
        yb = y_t[idx]
        pb = p[idx]
        roc_vals.append(float(roc_auc_score(yb, pb)))
        pr_vals.append(float(average_precision_score(yb, pb)))

    return {
        "computed": True,
        "n_boot": n_boot,
        "roc_auc_ci95": [
            round(float(np.percentile(roc_vals, 2.5)), 6),
            round(float(np.percentile(roc_vals, 97.5)), 6),
        ],
        "pr_auc_ci95": [
            round(float(np.percentile(pr_vals, 2.5)), 6),
            round(float(np.percentile(pr_vals, 97.5)), 6),
        ],
    }


def evaluate_extended_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    threshold: float,
    split_name: str,
    epochs: Sequence[int] | None = None,
    repository_count: int = 1,
    unknown_count: int = 0,
    compute_ci: bool = True,
) -> dict[str, Any]:
    """Compute complete imbalanced classification metrics, F0.5, curves, and CIs."""
    base = evaluate_predictions(
        y_true, y_prob, threshold=threshold, split_name=split_name
    )
    y_t = np.asarray(y_true, dtype=np.int64)
    p = validate_probabilities(y_prob)
    y_pred = (p >= float(threshold)).astype(np.int64)

    f05 = float(fbeta_score(y_t, y_pred, beta=0.5, zero_division=0))
    n_tot = int(len(y_t))
    n_pos = int(np.sum(y_t == 1))
    prevalence = round(n_pos / n_tot, 6) if n_tot else 0.0

    period_start = (
        datetime.fromtimestamp(min(epochs), tz=timezone.utc).isoformat()
        if epochs
        else None
    )
    period_end = (
        datetime.fromtimestamp(max(epochs), tz=timezone.utc).isoformat()
        if epochs
        else None
    )

    base["f05_score"] = round(f05, 6)
    base["positive_prevalence"] = prevalence
    base["unknown_excluded_count"] = int(unknown_count)
    base["repository_count"] = int(repository_count)
    base["evaluation_period"] = {
        "start_utc": period_start,
        "end_utc": period_end,
    }
    base["roc_curve"] = _downsample_roc_curve(y_t, p)
    base["confidence_intervals"] = (
        compute_bootstrap_auc_cis(y_t, p)
        if compute_ci
        else {"computed": False, "reason": "Bootstrap CI disabled."}
    )
    return base


def load_supervised_repo_records(
    *,
    repo_id: str,
    features_jsonl: Path,
    feature_columns: Sequence[str] = CANONICAL_FEATURE_COLUMNS,
) -> dict[str, Any]:
    """Load commit_features.jsonl, exclude 'unknown' labels strictly, and preserve 68-feature order."""
    cols = [
        c for c in feature_columns if c not in EXCLUDED_LEAKAGE_AND_META_FIELDS
    ]
    if len(cols) != 68:
        raise ValueError(f"Expected 68 canonical feature columns, got {len(cols)}.")

    raw_records = load_jsonl(features_jsonl)
    eligible: list[dict[str, Any]] = []
    unknown_count = 0
    seen_shas: set[str] = set()

    for rec in raw_records:
        sha = str(rec["commit_sha"])
        if sha in seen_shas:
            continue
        seen_shas.add(sha)
        lbl = rec.get("label")
        if lbl == "unknown":
            unknown_count += 1
            continue
        if lbl not in (0, 1):
            raise ValueError(f"Unexpected label {lbl!r} in '{repo_id}' ({sha}).")
        feats = rec.get("features") or {}
        missing_schema = [c for c in cols if c not in feats]
        if missing_schema:
            raise ValueError(
                f"Repository '{repo_id}' missing {len(missing_schema)} schema feature(s): {missing_schema[:5]}"
            )
        eligible.append(rec)

    eligible.sort(key=lambda r: (int(r["commit_timestamp_epoch"]), str(r["commit_sha"])))
    X, y, shas, epochs = _records_to_matrix(eligible, cols)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    return {
        "repository_id": repo_id,
        "feature_columns": cols,
        "total_records": len(raw_records),
        "unknown_excluded_count": unknown_count,
        "eligible_count": len(eligible),
        "positive_count": n_pos,
        "negative_count": n_neg,
        "positive_prevalence": round(n_pos / len(eligible), 6) if eligible else 0.0,
        "records": eligible,
        "X": X,
        "y": y,
        "shas": shas,
        "epochs": epochs,
    }


def _chronological_train_val_split(
    records: Sequence[dict[str, Any]],
    feature_columns: Sequence[str],
    train_ratio: float = 0.85,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split a single training repository chronologically (equal timestamps stay together)."""
    ordered = sorted(
        records,
        key=lambda r: (int(r["commit_timestamp_epoch"]), str(r["commit_sha"])),
    )
    n = len(ordered)
    i1 = max(1, min(n - 1, int(round(n * train_ratio))))
    while i1 < n - 1 and int(ordered[i1]["commit_timestamp_epoch"]) == int(
        ordered[i1 - 1]["commit_timestamp_epoch"]
    ):
        i1 += 1
    tr = ordered[:i1]
    va = ordered[i1:]
    X_tr, y_tr, _, _ = _records_to_matrix(tr, feature_columns)
    X_va, y_va, _, _ = _records_to_matrix(va, feature_columns)
    return X_tr, y_tr, X_va, y_va


def run_within_repository_temporal_eval(
    *,
    repo_id: str,
    features_jsonl: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    max_fpr: float = 0.30,
    random_state: int = 42,
) -> dict[str, Any]:
    """Strategy A: Within-repository chronological train / val / untouched test evaluation."""
    ds = load_supervised_repo_records(repo_id=repo_id, features_jsonl=features_jsonl)
    if ds["positive_count"] < 6:
        return {
            "repository_id": repo_id,
            "status": "insufficient_positive_labels",
            "reason": (
                f"Repository '{repo_id}' has only {ds['positive_count']} SZZ positive label(s); "
                "chronological train/val/test training requires sufficient positives across splits."
            ),
            "dataset_summary": {
                "total_records": ds["total_records"],
                "eligible_count": ds["eligible_count"],
                "positive_count": ds["positive_count"],
                "negative_count": ds["negative_count"],
                "unknown_excluded_count": ds["unknown_excluded_count"],
                "positive_prevalence": ds["positive_prevalence"],
            },
            "models": [],
        }

    prepared = prepare_chronological_dataset(
        feature_records=ds["records"],
        schema_feature_columns=ds["feature_columns"],
        train_ratio=train_ratio,
        val_ratio=val_ratio,
    )
    n_tr_pos = int(np.sum(prepared.y_train == 1))
    n_val_pos = int(np.sum(prepared.y_val == 1))
    n_test_pos = int(np.sum(prepared.y_test == 1))
    if n_tr_pos < 2 or n_val_pos == 0 or n_test_pos == 0:
        return {
            "repository_id": repo_id,
            "status": "insufficient_split_positives",
            "reason": (
                f"Chronological splits for '{repo_id}' lack positive examples in every split "
                f"(train_pos={n_tr_pos}, val_pos={n_val_pos}, test_pos={n_test_pos})."
            ),
            "splits": prepared.split_summaries,
            "models": [],
        }

    specs = build_model_specs(
        scale_pos_weight=prepared.class_weight_info["scale_pos_weight"],
        random_state=random_state,
    )
    models_out: list[dict[str, Any]] = []
    for spec in specs:
        if not spec.available or spec.pipeline is None:
            continue
        spec.pipeline.fit(prepared.X_train, prepared.y_train)
        val_probs = spec.pipeline.predict_proba(prepared.X_val)[:, 1]
        thr_doc = select_validation_threshold(prepared.y_val, val_probs, max_fpr=max_fpr)
        thr = float(thr_doc["selected_threshold"])
        val_metrics = evaluate_extended_metrics(
            prepared.y_val,
            val_probs,
            threshold=thr,
            split_name="validation",
            epochs=prepared.val_epochs,
            repository_count=1,
            unknown_count=prepared.unknown_excluded_count,
        )
        test_probs = spec.pipeline.predict_proba(prepared.X_test)[:, 1]
        test_metrics = evaluate_extended_metrics(
            prepared.y_test,
            test_probs,
            threshold=thr,
            split_name="test",
            epochs=prepared.test_epochs,
            repository_count=1,
            unknown_count=prepared.unknown_excluded_count,
        )
        models_out.append(
            {
                "name": spec.name,
                "display_name": spec.display_name,
                "frozen_threshold": thr,
                "validation_metrics": val_metrics,
                "test_metrics": test_metrics,
            }
        )

    best_val = max(
        models_out,
        key=lambda m: (
            m["validation_metrics"]["pr_auc"] or -1.0,
            m["validation_metrics"]["f1_score"],
            -m["validation_metrics"]["brier_score"],
        ),
    )
    return {
        "repository_id": repo_id,
        "status": "evaluated",
        "selection_criterion": "validation_pr_auc_no_test_tuning",
        "selected_model_name": best_val["name"],
        "splits": prepared.split_summaries,
        "dataset_summary": {
            "total_records": ds["total_records"],
            "eligible_count": ds["eligible_count"],
            "positive_count": ds["positive_count"],
            "negative_count": ds["negative_count"],
            "unknown_excluded_count": ds["unknown_excluded_count"],
            "positive_prevalence": ds["positive_prevalence"],
        },
        "models": models_out,
    }


def run_cross_repository_transfer_eval(
    *,
    models_dir: Path,
    external_datasets: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Strategy C: Evaluate frozen FastAPI production models on external repositories without retraining."""
    comp = json.loads((models_dir / "model_comparison.json").read_text(encoding="utf-8"))
    meta = json.loads((models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    thresholds = {
        str(m["name"]): float(m.get("frozen_threshold", 0.5))
        for m in comp.get("models", [])
    }
    pipelines = {
        "logistic_regression": joblib.load(models_dir / "logistic_regression_pipeline.joblib"),
        "random_forest": joblib.load(models_dir / "random_forest_pipeline.joblib"),
        "xgboost": joblib.load(models_dir / "xgboost_pipeline.joblib"),
    }

    per_repo_results: list[dict[str, Any]] = []
    for repo_id, ds in external_datasets.items():
        model_evals: list[dict[str, Any]] = []
        for mname, pipe in pipelines.items():
            thr = thresholds.get(mname, float(meta["selected_threshold"]))
            probs = pipe.predict_proba(ds["X"])[:, 1]
            metrics = evaluate_extended_metrics(
                ds["y"],
                probs,
                threshold=thr,
                split_name=f"transfer_{repo_id}",
                epochs=ds["epochs"],
                repository_count=1,
                unknown_count=ds["unknown_excluded_count"],
            )
            model_evals.append(
                {
                    "name": mname,
                    "is_production_selected": mname == meta["selected_model_name"],
                    "frozen_fastapi_threshold": thr,
                    "metrics": metrics,
                }
            )
        per_repo_results.append(
            {
                "repository_id": repo_id,
                "positive_count": ds["positive_count"],
                "negative_count": ds["negative_count"],
                "unknown_excluded_count": ds["unknown_excluded_count"],
                "positive_prevalence": ds["positive_prevalence"],
                "sparse_positive_warning": (
                    f"Only {ds['positive_count']} positive commits (< 10); metrics carry high sampling uncertainty."
                    if ds["positive_count"] < 10
                    else None
                ),
                "models": model_evals,
            }
        )

    return {
        "strategy": "cross_repository_transfer_frozen_fastapi",
        "source_training_repository": str(meta["repository_id"]),
        "production_selected_model": str(meta["selected_model_name"]),
        "retrained_or_tuned_on_target": False,
        "repositories": per_repo_results,
    }


def run_leave_one_repository_out_eval(
    *,
    eligible_datasets: dict[str, dict[str, Any]],
    models_output_dir: Path,
    max_fpr: float = 0.30,
    random_state: int = 42,
) -> dict[str, Any]:
    """Strategy B: Leave-One-Repository-Out (LORO) training and held-out repository evaluation.

    Strictly ensures zero commits from the held-out repository enter feature preprocessing,
    class weights, model fitting, or validation threshold selection.
    """
    repo_ids = list(eligible_datasets.keys())
    if len(repo_ids) < 2:
        return {
            "status": "insufficient_repositories",
            "reason": "At least 2 eligible repositories are required for LORO evaluation.",
            "folds": [],
            "saved_models": [],
        }

    models_output_dir.mkdir(parents=True, exist_ok=True)
    folds: list[dict[str, Any]] = []
    saved_models: list[dict[str, Any]] = []

    for held_out_id in repo_ids:
        train_repo_ids = [r for r in repo_ids if r != held_out_id]
        held_ds = eligible_datasets[held_out_id]

        X_tr_parts: list[np.ndarray] = []
        y_tr_parts: list[np.ndarray] = []
        X_va_parts: list[np.ndarray] = []
        y_va_parts: list[np.ndarray] = []
        for tr_id in train_repo_ids:
            tr_ds = eligible_datasets[tr_id]
            X_tr_i, y_tr_i, X_va_i, y_va_i = _chronological_train_val_split(
                tr_ds["records"], tr_ds["feature_columns"], train_ratio=0.85
            )
            X_tr_parts.append(X_tr_i)
            y_tr_parts.append(y_tr_i)
            X_va_parts.append(X_va_i)
            y_va_parts.append(y_va_i)

        X_train = np.vstack(X_tr_parts)
        y_train = np.concatenate(y_tr_parts)
        X_val = np.vstack(X_va_parts)
        y_val = np.concatenate(y_va_parts)
        cw = compute_training_class_weights(y_train)

        specs = build_model_specs(
            scale_pos_weight=cw["scale_pos_weight"], random_state=random_state
        )
        fold_models: list[dict[str, Any]] = []
        trained_pipes: dict[str, Any] = {}

        for spec in specs:
            if not spec.available or spec.pipeline is None:
                continue
            spec.pipeline.fit(X_train, y_train)
            trained_pipes[spec.name] = spec.pipeline

            val_probs = spec.pipeline.predict_proba(X_val)[:, 1]
            thr_doc = select_validation_threshold(y_val, val_probs, max_fpr=max_fpr)
            thr = float(thr_doc["selected_threshold"])
            val_metrics = evaluate_extended_metrics(
                y_val,
                val_probs,
                threshold=thr,
                split_name=f"loro_val_excl_{held_out_id}",
                repository_count=len(train_repo_ids),
            )
            held_probs = spec.pipeline.predict_proba(held_ds["X"])[:, 1]
            held_metrics = evaluate_extended_metrics(
                held_ds["y"],
                held_probs,
                threshold=thr,
                split_name=f"loro_heldout_{held_out_id}",
                epochs=held_ds["epochs"],
                repository_count=1,
                unknown_count=held_ds["unknown_excluded_count"],
            )
            fold_models.append(
                {
                    "name": spec.name,
                    "display_name": spec.display_name,
                    "frozen_threshold": thr,
                    "validation_metrics": val_metrics,
                    "held_out_metrics": held_metrics,
                }
            )

        best_val = max(
            fold_models,
            key=lambda m: (
                m["validation_metrics"]["pr_auc"] or -1.0,
                m["validation_metrics"]["f1_score"],
                -m["validation_metrics"]["brier_score"],
            ),
        )
        winner_name = best_val["name"]
        model_id = f"exp-loro-excl-{held_out_id}-{winner_name}"
        artifact_path = models_output_dir / f"{model_id}.joblib"
        joblib.dump(trained_pipes[winner_name], artifact_path)

        saved_models.append(
            {
                "model_id": model_id,
                "base_algorithm": winner_name,
                "training_repositories": train_repo_ids,
                "held_out_repository": held_out_id,
                "trained_at_utc": datetime.now(timezone.utc).isoformat(),
                "feature_schema_version": "phase_8_5_v1_68cols",
                "labeling_methodology": "Refined_SZZ_180d_unknown_excluded",
                "validation_strategy": "leave_one_repository_out",
                "selected_threshold": best_val["frozen_threshold"],
                "calibration_status": "uncalibrated",
                "is_production_default": False,
                "artifact_path": str(artifact_path),
                "artifact_sha256": compute_sha256(artifact_path),
                "evaluation_metrics": best_val["held_out_metrics"],
            }
        )

        folds.append(
            {
                "held_out_repository": held_out_id,
                "training_repositories": train_repo_ids,
                "train_samples": int(len(y_train)),
                "train_positives": int(np.sum(y_train == 1)),
                "val_samples": int(len(y_val)),
                "val_positives": int(np.sum(y_val == 1)),
                "held_out_samples": held_ds["eligible_count"],
                "held_out_positives": held_ds["positive_count"],
                "held_out_prevalence": held_ds["positive_prevalence"],
                "selected_on_validation_model": winner_name,
                "models": fold_models,
            }
        )

    return {
        "status": "evaluated",
        "eligible_repositories": repo_ids,
        "folds": folds,
        "saved_models": saved_models,
    }


def _fit_and_eval_calibrators(
    *,
    y_val: np.ndarray,
    val_probs: np.ndarray,
    eval_sets: dict[str, tuple[np.ndarray, np.ndarray]],
    models_output_dir: Path,
    base_model_name: str,
) -> dict[str, Any]:
    """Fit post-hoc Platt & Isotonic calibrators STRICTLY on validation probabilities."""
    p_val = np.clip(validate_probabilities(val_probs), 1e-6, 1.0 - 1e-6)
    logits_val = np.log(p_val / (1.0 - p_val)).reshape(-1, 1)

    platt = LogisticRegression(C=1.0, solver="lbfgs")
    platt.fit(logits_val, y_val)

    iso = IsotonicRegression(out_of_bounds="clip")
    iso.fit(p_val, y_val)

    cal_artifacts: list[dict[str, Any]] = []
    models_output_dir.mkdir(parents=True, exist_ok=True)
    for cal_name, cal_obj in (("platt_sigmoid", platt), ("isotonic", iso)):
        cal_id = f"exp-cal-{base_model_name}-{cal_name}"
        out_path = models_output_dir / f"{cal_id}.joblib"
        joblib.dump({"method": cal_name, "calibrator": cal_obj}, out_path)
        cal_artifacts.append(
            {
                "model_id": cal_id,
                "method": cal_name,
                "artifact_path": str(out_path),
                "artifact_sha256": compute_sha256(out_path),
            }
        )

    def _apply(cal_method: str, raw_p: np.ndarray) -> np.ndarray:
        clipped = np.clip(validate_probabilities(raw_p), 1e-6, 1.0 - 1e-6)
        if cal_method == "platt_sigmoid":
            logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
            return platt.predict_proba(logits)[:, 1]
        return np.asarray(iso.predict(clipped), dtype=np.float64)

    def _cal_summary(y_t: np.ndarray, p_s: np.ndarray) -> dict[str, Any]:
        n_pos = int(np.sum(y_t == 1))
        brier = round(float(brier_score_loss(y_t, p_s)), 6)
        n_bins = min(10, max(3, n_pos)) if n_pos > 0 else 3
        try:
            prob_true, prob_pred = calibration_curve(
                y_t, p_s, n_bins=n_bins, strategy="quantile"
            )
            ece = (
                round(float(np.mean(np.abs(prob_true - prob_pred))), 6)
                if len(prob_true) > 0
                else None
            )
            bins = [
                {"mean_predicted_prob": round(float(pp), 6), "observed_positive_rate": round(float(pt), 6)}
                for pp, pt in zip(prob_pred, prob_true)
            ]
        except ValueError:
            ece = None
            bins = []
        return {
            "brier_score": brier,
            "mean_abs_bin_error": ece,
            "mean_predicted_prob": round(float(np.mean(p_s)), 6),
            "observed_positive_rate": round(float(np.mean(y_t)), 6),
            "bins": bins,
        }

    per_eval: dict[str, Any] = {}
    for split_key, (y_eval, raw_p) in eval_sets.items():
        platt_p = _apply("platt_sigmoid", raw_p)
        iso_p = _apply("isotonic", raw_p)

        sweep = []
        for thr in (0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.85):
            sweep.append(
                {
                    "threshold": thr,
                    "uncalibrated": evaluate_predictions(y_eval, raw_p, threshold=thr, split_name=split_key),
                }
            )
        compact_sweep = [
            {
                "threshold": row["threshold"],
                "precision": row["uncalibrated"]["precision"],
                "recall": row["uncalibrated"]["recall"],
                "f1_score": row["uncalibrated"]["f1_score"],
                "fpr": row["uncalibrated"]["false_positive_rate"],
            }
            for row in sweep
        ]

        per_eval[split_key] = {
            "sample_count": int(len(y_eval)),
            "positive_count": int(np.sum(y_eval == 1)),
            "uncalibrated": _cal_summary(y_eval, raw_p),
            "platt_sigmoid": _cal_summary(y_eval, platt_p),
            "isotonic": _cal_summary(y_eval, iso_p),
            "threshold_sensitivity": compact_sweep,
        }

    return {
        "fit_split": "fastapi_validation_only",
        "fit_samples": int(len(y_val)),
        "fit_positives": int(np.sum(y_val == 1)),
        "calibration_caveat": (
            f"FastAPI validation split has only {int(np.sum(y_val == 1))} positive samples; "
            "post-hoc calibration parameters carry high small-sample variance and are kept experimental."
        ),
        "saved_calibrators": cal_artifacts,
        "evaluations": per_eval,
    }


def run_calibration_and_threshold_analysis(
    *,
    models_dir: Path,
    fastapi_features_jsonl: Path,
    external_datasets: dict[str, dict[str, Any]],
    experiments_models_dir: Path,
) -> dict[str, Any]:
    """Evaluate raw calibration, fit experimental calibrators on FastAPI val only, inspect untouched test & external."""
    rf_pipe = joblib.load(models_dir / "random_forest_pipeline.joblib")
    meta = json.loads((models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    fast_recs = load_jsonl(fastapi_features_jsonl)
    prep = prepare_chronological_dataset(
        feature_records=fast_recs,
        schema_feature_columns=CANONICAL_FEATURE_COLUMNS,
    )

    val_probs = rf_pipe.predict_proba(prep.X_val)[:, 1]
    test_probs = rf_pipe.predict_proba(prep.X_test)[:, 1]

    eval_sets: dict[str, tuple[np.ndarray, np.ndarray]] = {
        "fastapi_test": (prep.y_test, test_probs),
    }
    for repo_id, ds in external_datasets.items():
        eval_sets[repo_id] = (ds["y"], rf_pipe.predict_proba(ds["X"])[:, 1])

    res = _fit_and_eval_calibrators(
        y_val=prep.y_val,
        val_probs=val_probs,
        eval_sets=eval_sets,
        models_output_dir=experiments_models_dir,
        base_model_name=str(meta["selected_model_name"]),
    )
    res["source_model"] = str(meta["selected_model_name"])
    return res


def run_domain_shift_analysis(
    *,
    fastapi_features_jsonl: Path,
    external_datasets: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Quantify feature distribution shift, missingness delta, AST availability, and label prevalence shift."""
    fast_ds = load_supervised_repo_records(
        repo_id="fastapi", features_jsonl=fastapi_features_jsonl
    )
    prep = prepare_chronological_dataset(
        feature_records=fast_ds["records"],
        schema_feature_columns=CANONICAL_FEATURE_COLUMNS,
    )
    X_base = prep.X_train
    y_base = prep.y_train
    cols = fast_ds["feature_columns"]
    base_prev = float(np.mean(y_base))
    py_idx = cols.index("ast_py_files_analyzed")
    churn_idx = cols.index("total_churn")
    files_idx = cols.index("files_changed")
    auth_idx = cols.index("author_prev_commit_count")

    base_ast_cov = float(np.mean(X_base[:, py_idx] > 0))

    reports: list[dict[str, Any]] = []
    for repo_id, ds in external_datasets.items():
        X_ext = ds["X"]
        y_ext = ds["y"]

        drifted_features: list[dict[str, Any]] = []
        ks_high_count = 0
        mean_abs_missing_delta: list[float] = []

        for j, col in enumerate(cols):
            col_base = X_base[:, j]
            col_ext = X_ext[:, j]
            miss_base = float(np.mean(np.isnan(col_base)))
            miss_ext = float(np.mean(np.isnan(col_ext)))
            miss_delta = miss_ext - miss_base
            mean_abs_missing_delta.append(abs(miss_delta))

            vb = col_base[~np.isnan(col_base)]
            ve = col_ext[~np.isnan(col_ext)]
            if len(vb) >= 5 and len(ve) >= 5:
                ks_stat, ks_p = ks_2samp(vb, ve)
                std_b = float(np.std(vb))
                z_shift = abs(float(np.mean(ve)) - float(np.mean(vb))) / (std_b if std_b > 1e-8 else 1.0)
            else:
                ks_stat, ks_p, z_shift = 1.0, 0.0, abs(miss_delta) * 10.0

            if ks_stat >= 0.30:
                ks_high_count += 1
            drifted_features.append(
                {
                    "feature": col,
                    "ks_statistic": round(float(ks_stat), 4),
                    "ks_p_value": round(float(ks_p), 6),
                    "z_mean_shift": round(float(z_shift), 4),
                    "missing_rate_base": round(miss_base, 4),
                    "missing_rate_external": round(miss_ext, 4),
                    "missing_rate_delta": round(miss_delta, 4),
                }
            )

        drifted_features.sort(key=lambda d: d["ks_statistic"], reverse=True)
        ext_ast_cov = float(np.mean(X_ext[:, py_idx] > 0))
        ext_prev = float(np.mean(y_ext)) if len(y_ext) > 0 else 0.0
        substantial_shift = (ks_high_count / len(cols)) >= 0.25 or abs(ext_ast_cov - base_ast_cov) >= 0.50

        reports.append(
            {
                "repository_id": repo_id,
                "sample_count": ds["eligible_count"],
                "baseline_train_count": int(len(X_base)),
                "substantial_domain_shift_flagged": substantial_shift,
                "shifted_feature_fraction_ks_ge_0_30": round(ks_high_count / len(cols), 4),
                "mean_abs_missing_rate_delta": round(float(np.mean(mean_abs_missing_delta)), 4),
                "python_ast_coverage_base": round(base_ast_cov, 4),
                "python_ast_coverage_external": round(ext_ast_cov, 4),
                "commit_churn_median_base": round(float(np.median(X_base[:, churn_idx])), 2),
                "commit_churn_median_external": round(float(np.median(X_ext[:, churn_idx])), 2),
                "files_changed_median_base": round(float(np.median(X_base[:, files_idx])), 2),
                "files_changed_median_external": round(float(np.median(X_ext[:, files_idx])), 2),
                "author_prev_commits_median_base": round(float(np.median(X_base[:, auth_idx])), 2),
                "author_prev_commits_median_external": round(float(np.median(X_ext[:, auth_idx])), 2),
                "label_prevalence_base": round(base_prev, 6),
                "label_prevalence_external": round(ext_prev, 6),
                "label_prevalence_delta": round(ext_prev - base_prev, 6),
                "top_drifted_features": drifted_features[:12],
            }
        )

    return {
        "baseline_repository": "fastapi_train_split",
        "conceptual_framework": {
            "feature_distribution_shift": "Changes in P(X) across repositories (e.g., commit churn, developer cadence, Python vs TypeScript AST missingness).",
            "label_distribution_shift": "Changes in P(Y) positive bug-inducing prevalence caused by issue tracking habits or release velocity.",
            "concept_drift": "Changes in P(Y|X), where identical feature patterns (e.g., high entropy or refactor size) correspond to different bug likelihoods across projects.",
        },
        "repositories": reports,
    }


def _compute_repo_global_shap(
    explainer: ModelShapExplainer,
    X_sample: np.ndarray,
    feature_columns: Sequence[str],
) -> list[dict[str, Any]]:
    shap_res = explainer.explain_matrix(X_sample)
    sv = shap_res.shap_values_transformed
    n_rows = sv.shape[0]
    n_base = len(feature_columns)
    base_sv = np.zeros((n_rows, n_base), dtype=np.float64)
    for j in range(n_base):
        base_sv[:, j] = sv[:, j]
    for t_idx, b_idx in explainer.mapping.indicator_to_base_index.items():
        base_sv[:, b_idx] += sv[:, t_idx]

    ranked = []
    for j, col in enumerate(feature_columns):
        ranked.append(
            {
                "feature": col,
                "mean_abs_shap": round(float(np.mean(np.abs(base_sv[:, j]))), 8),
                "mean_shap": round(float(np.mean(base_sv[:, j])), 8),
            }
        )
    ranked.sort(key=lambda item: item["mean_abs_shap"], reverse=True)
    for idx, item in enumerate(ranked, start=1):
        item["rank"] = idx
    return ranked


def run_shap_stability_analysis(
    *,
    models_dir: Path,
    fastapi_features_jsonl: Path,
    datasets: dict[str, dict[str, Any]],
    sample_size: int = 250,
    random_state: int = 42,
) -> dict[str, Any]:
    """Compare global TreeSHAP feature importance rankings and top-K stability across repositories."""
    rf_pipe = joblib.load(models_dir / "random_forest_pipeline.joblib")
    fast_ds = load_supervised_repo_records(
        repo_id="fastapi", features_jsonl=fastapi_features_jsonl
    )
    prep = prepare_chronological_dataset(
        feature_records=fast_ds["records"],
        schema_feature_columns=CANONICAL_FEATURE_COLUMNS,
    )
    bg_n = min(100, len(prep.X_train))
    explainer = ModelShapExplainer(
        model_name="random_forest",
        pipeline=rf_pipe,
        base_feature_columns=CANONICAL_FEATURE_COLUMNS,
        background_raw=prep.X_train[:bg_n],
    )

    rng = np.random.default_rng(random_state)
    rankings_by_repo: dict[str, list[dict[str, Any]]] = {}
    all_inputs = {"fastapi": fast_ds, **datasets}

    for repo_id, ds in all_inputs.items():
        X_full = ds["X"]
        if len(X_full) > sample_size:
            idx = np.sort(rng.choice(len(X_full), size=sample_size, replace=False))
            X_sub = X_full[idx]
        else:
            X_sub = X_full
        rankings_by_repo[repo_id] = _compute_repo_global_shap(
            explainer, X_sub, CANONICAL_FEATURE_COLUMNS
        )

    base_map = {item["feature"]: item["mean_abs_shap"] for item in rankings_by_repo["fastapi"]}
    base_vec = [base_map[c] for c in CANONICAL_FEATURE_COLUMNS]
    base_top10 = {item["feature"] for item in rankings_by_repo["fastapi"][:10]}

    comparisons: list[dict[str, Any]] = []
    for repo_id, ranking in rankings_by_repo.items():
        if repo_id == "fastapi":
            continue
        ext_map = {item["feature"]: item["mean_abs_shap"] for item in ranking}
        ext_vec = [ext_map[c] for c in CANONICAL_FEATURE_COLUMNS]
        rho, p_val = spearmanr(base_vec, ext_vec)
        ext_top10 = {item["feature"] for item in ranking[:10]}
        overlap = sorted(base_top10 & ext_top10)
        comparisons.append(
            {
                "repository_id": repo_id,
                "spearman_rank_correlation": round(float(rho), 4) if np.isfinite(rho) else 0.0,
                "spearman_p_value": round(float(p_val), 6) if np.isfinite(p_val) else 1.0,
                "top10_overlap_count": len(overlap),
                "top10_jaccard": round(len(overlap) / len(base_top10 | ext_top10), 4),
                "shared_top10_features": overlap,
                "top5_features": ranking[:5],
                "stability_warning": (
                    "Substantial rank divergence vs FastAPI baseline; SHAP values reflect tree-model feature sensitivities under domain shift rather than causal defect proof."
                    if float(rho) < 0.70
                    else None
                ),
            }
        )

    return {
        "explainer_method": explainer.explainer_method,
        "sample_size_per_repo": sample_size,
        "baseline_top10": rankings_by_repo["fastapi"][:10],
        "comparisons": comparisons,
        "disclaimer": (
            "SHAP attributions explain the fitted Random Forest model predictions and are not causal proof of defect root causes; "
            "high distribution shift (e.g., missing AST features in TypeScript) alters attribution rankings."
        ),
    }
