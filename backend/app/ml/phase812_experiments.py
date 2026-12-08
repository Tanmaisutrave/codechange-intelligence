"""Phase 8.12 experimental cross-language robustness, training, LORO, calibration, and SHAP suite."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
from scipy.stats import spearmanr
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.cross_language_features import (
    LANG_AGNOSTIC_SCHEMA_DEFINITIONS,
    LANG_AWARE_SCHEMA_DEFINITIONS,
    PARSER_AVAILABILITY_FLAGS,
    SCHEMA_SET_A_ID,
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    get_experimental_schema_columns,
)
from ml.datasets.provenance import compute_sha256
from ml.evaluation.cross_repo import evaluate_extended_metrics
from ml.evaluation.metrics import validate_probabilities
from ml.evaluation.threshold_selector import select_validation_threshold
from ml.explainability.shap_explainer import ModelShapExplainer
from ml.features.feature_builder import FEATURE_SCHEMA_DEFINITIONS as BASELINE_68_DEFS
from ml.preprocessing.dataset_prep import (
    _records_to_matrix,
    compute_training_class_weights,
    load_jsonl,
    prepare_chronological_dataset,
)
from ml.training.trainers import check_xgboost_availability
from storage.experimental_registry import ExperimentalModelRegistry


class WithinLanguageMedianImputer(BaseEstimator, TransformerMixin):
    """Impute missing values using per-language training medians with global fallback.

    Accepts a feature matrix whose *last* column may optionally carry an integer language
    index, OR relies on a paired language sequence passed via ``fit_languages`` / fallback.
    For sklearn Pipeline compatibility inside cross-repo evaluation, ``X`` is passed as
    ``float64`` columns cleanly, and language lookup is supplied at transform/fit via a
    numeric prefix/meta-free API ``fit_with_languages(X, languages)`` / ``transform_with_languages``.
    """

    def __init__(self, *, add_indicator: bool = True) -> None:
        self.add_indicator = add_indicator

    def fit_with_languages(
        self, X: np.ndarray, languages: Sequence[str]
    ) -> WithinLanguageMedianImputer:
        X_arr = np.asarray(X, dtype=np.float64)
        n_cols = X_arr.shape[1]
        self.global_medians_ = np.zeros(n_cols, dtype=np.float64)
        for j in range(n_cols):
            col = X_arr[:, j]
            valid = col[~np.isnan(col)]
            self.global_medians_[j] = float(np.median(valid)) if len(valid) > 0 else 0.0

        self.lang_medians_: dict[str, np.ndarray] = {}
        lang_arr = np.asarray([str(l or "Unknown") for l in languages])
        for lang in sorted(set(lang_arr.tolist())):
            mask = lang_arr == lang
            sub = X_arr[mask]
            med = np.array(self.global_medians_, copy=True)
            for j in range(n_cols):
                col = sub[:, j]
                valid = col[~np.isnan(col)]
                if len(valid) >= 3:
                    med[j] = float(np.median(valid))
            self.lang_medians_[lang] = med

        self.indicator_: MissingIndicator | None = None
        if self.add_indicator:
            ind = MissingIndicator(features="missing-only", error_on_new=False)
            ind.fit(X_arr)
            self.indicator_ = ind
        return self

    def transform_with_languages(
        self, X: np.ndarray, languages: Sequence[str]
    ) -> np.ndarray:
        X_arr = np.array(X, dtype=np.float64, copy=True)
        for i, lang in enumerate(languages):
            med = self.lang_medians_.get(str(lang or "Unknown"), self.global_medians_)
            nan_mask = np.isnan(X_arr[i])
            if np.any(nan_mask):
                X_arr[i, nan_mask] = med[nan_mask]
        if self.indicator_ is not None:
            ind_mat = self.indicator_.transform(np.asarray(X, dtype=np.float64)).astype(
                np.float64
            )
            return np.hstack([X_arr, ind_mat])
        return X_arr


def _build_sklearn_pipeline(
    *,
    model_name: str,
    scale_pos_weight: float,
    add_indicator: bool = True,
    random_state: int = 42,
) -> Pipeline:
    steps_prep: list[tuple[str, Any]] = [
        (
            "imputer",
            SimpleImputer(
                strategy="median",
                add_indicator=add_indicator,
                keep_empty_features=True,
            ),
        )
    ]
    if model_name == "logistic_regression":
        steps_prep.append(("scaler", StandardScaler()))
        clf: Any = LogisticRegression(
            C=0.5,
            max_iter=2000,
            class_weight="balanced",
            solver="lbfgs",
            random_state=random_state,
        )
    elif model_name == "random_forest":
        clf = RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_leaf=5,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=4,
        )
    elif model_name == "xgboost":
        xgb_ok, _ver, _reason = check_xgboost_availability()
        if not xgb_ok:
            raise RuntimeError("xgboost not available")
        import xgboost as xgb  # type: ignore[import-not-found]

        clf = xgb.XGBClassifier(
            n_estimators=250,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=2.0,
            scale_pos_weight=scale_pos_weight,
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=4,
        )
    else:
        raise ValueError(f"Unsupported model '{model_name}'.")

    return Pipeline(steps=[("preprocess", Pipeline(steps_prep)), ("classifier", clf)])


def _prediction_distribution_stats(
    probs: np.ndarray, *, threshold: float
) -> dict[str, Any]:
    p = validate_probabilities(probs)
    return {
        "mean_prob": round(float(np.mean(p)), 6),
        "median_prob": round(float(np.median(p)), 6),
        "std_prob": round(float(np.std(p)), 6),
        "p90_prob": round(float(np.percentile(p, 90)), 6),
        "max_prob": round(float(np.max(p)), 6),
        "positive_prediction_rate": round(float(np.mean(p >= float(threshold))), 6),
        "predicted_positive_count": int(np.sum(p >= float(threshold))),
    }


def load_aligned_repo_bundle(
    *,
    repo_id: str,
    baseline_features_jsonl: Path,
    cross_lang_features_jsonl: Path,
) -> dict[str, Any]:
    """Load baseline 68-feature records and Phase 8.12 cross-lang records strictly aligned by commit."""
    base_raw = [r for r in load_jsonl(baseline_features_jsonl) if r.get("label") in (0, 1)]
    xl_raw = load_jsonl(cross_lang_features_jsonl)
    unk_count = sum(1 for r in xl_raw if r.get("label") == "unknown")
    xl_elig = [r for r in xl_raw if r.get("label") in (0, 1)]

    base_map = {str(r["commit_sha"]): r for r in base_raw}
    xl_elig.sort(key=lambda r: (int(r["commit_timestamp_epoch"]), str(r["commit_sha"])))

    aligned_base: list[dict[str, Any]] = []
    aligned_xl: list[dict[str, Any]] = []
    for rec in xl_elig:
        sha = str(rec["commit_sha"])
        if sha not in base_map:
            raise KeyError(f"Baseline alignment mismatch for {repo_id}:{sha}")
        if int(base_map[sha]["label"]) != int(rec["label"]):
            raise ValueError(f"Label mismatch between baseline and cross-lang for {sha}")
        aligned_base.append(base_map[sha])
        aligned_xl.append(rec)

    cols_a = get_experimental_schema_columns(SCHEMA_SET_A_ID)
    cols_b = get_experimental_schema_columns(SCHEMA_SET_B_ID)
    cols_c = get_experimental_schema_columns(SCHEMA_SET_C_ID)

    X_a, y_a, shas, epochs = _records_to_matrix(aligned_base, cols_a)
    X_b, y_b, _shas_b, _ep_b = _records_to_matrix(aligned_xl, cols_b)
    X_c, y_c, _shas_c, _ep_c = _records_to_matrix(aligned_xl, cols_c)

    if not np.array_equal(y_a, y_c):
        raise ValueError(f"Label alignment verification failed for {repo_id}")

    langs = [str(r.get("primary_language") or "Unknown") for r in aligned_xl]
    src_langs = [str(r.get("primary_source_language") or "Unknown") for r in aligned_xl]
    n_pos = int(np.sum(y_c == 1))
    n_neg = int(np.sum(y_c == 0))

    return {
        "repository_id": repo_id,
        "ecosystem_language": "TypeScript" if repo_id == "hono" else "Python",
        "total_records": len(xl_raw),
        "unknown_excluded_count": unk_count,
        "eligible_count": len(y_c),
        "positive_count": n_pos,
        "negative_count": n_neg,
        "positive_prevalence": round(n_pos / len(y_c), 6) if len(y_c) else 0.0,
        "shas": shas,
        "epochs": epochs,
        "primary_languages": langs,
        "primary_source_languages": src_langs,
        "baseline_records": aligned_base,
        "cross_lang_records": aligned_xl,
        "matrices": {
            SCHEMA_SET_A_ID: X_a,
            SCHEMA_SET_B_ID: X_b,
            SCHEMA_SET_C_ID: X_c,
        },
        "y": y_c,
    }


def _extract_variant_matrix(
    bundle: dict[str, Any],
    *,
    schema_id: str,
    columns: Sequence[str] | None = None,
) -> tuple[np.ndarray, list[str]]:
    all_cols = get_experimental_schema_columns(schema_id)
    X_full = bundle["matrices"][schema_id]
    if columns is None:
        return X_full, all_cols
    col_idx = [all_cols.index(c) for c in columns]
    return X_full[:, col_idx], list(columns)


def _train_val_split_indices(n: int, epochs: Sequence[int], train_ratio: float = 0.85) -> int:
    split = max(1, min(n - 1, int(round(n * train_ratio))))
    while split < n - 1 and int(epochs[split]) == int(epochs[split - 1]):
        split += 1
    return split


def _fit_eval_transfer_task(
    *,
    task_name: str,
    train_bundles: list[dict[str, Any]],
    test_bundle: dict[str, Any],
    schema_id: str,
    columns: Sequence[str] | None = None,
    model_name: str = "random_forest",
    add_indicator: bool = True,
    imputation_strategy: str = "training_median",
    max_fpr: float = 0.30,
    random_state: int = 42,
    save_model_path: Path | None = None,
) -> dict[str, Any]:
    """Fit purely on chronological train/val of train_bundles, evaluate on untouched test_bundle."""
    X_tr_l: list[np.ndarray] = []
    y_tr_l: list[np.ndarray] = []
    lang_tr_l: list[str] = []
    X_va_l: list[np.ndarray] = []
    y_va_l: list[np.ndarray] = []
    lang_va_l: list[str] = []

    used_cols: list[str] = []
    for b in train_bundles:
        X_mat, used_cols = _extract_variant_matrix(b, schema_id=schema_id, columns=columns)
        sp = _train_val_split_indices(len(b["y"]), b["epochs"], train_ratio=0.85)
        X_tr_l.append(X_mat[:sp])
        y_tr_l.append(b["y"][:sp])
        lang_tr_l.extend(b["primary_languages"][:sp])
        X_va_l.append(X_mat[sp:])
        y_va_l.append(b["y"][sp:])
        lang_va_l.extend(b["primary_languages"][sp:])

    X_train = np.vstack(X_tr_l)
    y_train = np.concatenate(y_tr_l)
    X_val = np.vstack(X_va_l)
    y_val = np.concatenate(y_va_l)
    cw = compute_training_class_weights(y_train)

    X_test, _ = _extract_variant_matrix(test_bundle, schema_id=schema_id, columns=used_cols)
    y_test = test_bundle["y"]
    test_langs = test_bundle["primary_languages"]

    if imputation_strategy == "within_language_training_median":
        wli = WithinLanguageMedianImputer(add_indicator=add_indicator)
        wli.fit_with_languages(X_train, lang_tr_l)
        X_tr_imp = wli.transform_with_languages(X_train, lang_tr_l)
        X_va_imp = wli.transform_with_languages(X_val, lang_va_l)
        X_te_imp = wli.transform_with_languages(X_test, test_langs)

        # Pass imputed numeric matrix into classifier directly
        clf_pipe = _build_sklearn_pipeline(
            model_name=model_name,
            scale_pos_weight=cw["scale_pos_weight"],
            add_indicator=False,
            random_state=random_state,
        )
        clf_pipe.fit(X_tr_imp, y_train)
        val_probs = clf_pipe.predict_proba(X_va_imp)[:, 1]
        thr_doc = select_validation_threshold(y_val, val_probs, max_fpr=max_fpr)
        thr = float(thr_doc["selected_threshold"])
        test_probs = clf_pipe.predict_proba(X_te_imp)[:, 1]
        fitted_artifact: Any = {"within_lang_imputer": wli, "pipeline": clf_pipe}
        X_for_miss = X_test
    else:
        pipe = _build_sklearn_pipeline(
            model_name=model_name,
            scale_pos_weight=cw["scale_pos_weight"],
            add_indicator=add_indicator,
            random_state=random_state,
        )
        pipe.fit(X_train, y_train)
        val_probs = pipe.predict_proba(X_val)[:, 1]
        thr_doc = select_validation_threshold(y_val, val_probs, max_fpr=max_fpr)
        thr = float(thr_doc["selected_threshold"])
        test_probs = pipe.predict_proba(X_test)[:, 1]
        fitted_artifact = pipe
        X_for_miss = X_test

    if save_model_path is not None:
        save_model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(fitted_artifact, save_model_path)

    compute_ci = test_bundle["positive_count"] >= 10
    metrics = evaluate_extended_metrics(
        y_test,
        test_probs,
        threshold=thr,
        split_name=task_name,
        epochs=test_bundle["epochs"],
        repository_count=1,
        unknown_count=test_bundle["unknown_excluded_count"],
        compute_ci=compute_ci,
    )
    dist = _prediction_distribution_stats(test_probs, threshold=thr)

    return {
        "task_name": task_name,
        "schema_id": schema_id,
        "feature_count": len(used_cols),
        "model_name": model_name,
        "add_missing_indicator": add_indicator,
        "imputation_strategy": imputation_strategy,
        "training_repositories": [b["repository_id"] for b in train_bundles],
        "target_repository": test_bundle["repository_id"],
        "target_language": test_bundle["ecosystem_language"],
        "frozen_threshold": thr,
        "target_positive_count": test_bundle["positive_count"],
        "target_eligible_count": test_bundle["eligible_count"],
        "target_prevalence": test_bundle["positive_prevalence"],
        "test_mean_missing_rate": round(float(np.mean(np.isnan(X_for_miss))), 6),
        "metrics": metrics,
        "prediction_distribution": dist,
    }


def run_missing_feature_robustness_ablation(
    *,
    bundles: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Step 5 Set D & Step 6: Controlled ablations evaluating missingness indicators & AST shortcuts."""
    cols_a = get_experimental_schema_columns(SCHEMA_SET_A_ID)
    cols_a_no_ast = [d["name"] for d in BASELINE_68_DEFS if d["group"] != "ast"]
    cols_b = get_experimental_schema_columns(SCHEMA_SET_B_ID)
    cols_c = get_experimental_schema_columns(SCHEMA_SET_C_ID)
    cols_c_no_parser_flags = [c for c in cols_c if c not in PARSER_AVAILABILITY_FLAGS]

    variants = [
        ("A_baseline_v1_68", SCHEMA_SET_A_ID, cols_a, True, "training_median"),
        ("D1_baseline_no_indicators", SCHEMA_SET_A_ID, cols_a, False, "training_median"),
        ("D2_baseline_drop_python_ast", SCHEMA_SET_A_ID, cols_a_no_ast, True, "training_median"),
        ("B_lang_agnostic_v1", SCHEMA_SET_B_ID, cols_b, True, "training_median"),
        ("D3_lang_agnostic_no_indicators", SCHEMA_SET_B_ID, cols_b, False, "training_median"),
        ("C_lang_aware_v1", SCHEMA_SET_C_ID, cols_c, True, "training_median"),
        ("D4_lang_aware_no_indicators", SCHEMA_SET_C_ID, cols_c, False, "training_median"),
        ("D5_lang_aware_drop_parser_flags", SCHEMA_SET_C_ID, cols_c_no_parser_flags, True, "training_median"),
        ("D6_lang_aware_within_lang_imputation", SCHEMA_SET_C_ID, cols_c, True, "within_language_training_median"),
    ]

    results: list[dict[str, Any]] = []
    for target_id in ("httpx", "hono"):
        for vname, sch_id, vcols, add_ind, imp_strat in variants:
            res = _fit_eval_transfer_task(
                task_name=f"ablation_{vname}_fastapi_to_{target_id}",
                train_bundles=[bundles["fastapi"]],
                test_bundle=bundles[target_id],
                schema_id=sch_id,
                columns=vcols,
                model_name="random_forest",
                add_indicator=add_ind,
                imputation_strategy=imp_strat,
            )
            res["variant"] = vname
            results.append(res)

    return {
        "source_repository": "fastapi",
        "classifier": "random_forest",
        "variants_tested": [v[0] for v in variants],
        "evaluations": results,
    }


def run_within_repo_feature_set_comparison(
    *,
    bundles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Evaluate Sets A, B, C cleanly on within-repo 70/15/15 chronological splits."""
    rows: list[dict[str, Any]] = []
    for repo_id in ("fastapi", "httpx", "hono", "click"):
        b = bundles[repo_id]
        if b["positive_count"] < 6:
            rows.append(
                {
                    "repository_id": repo_id,
                    "language": b["ecosystem_language"],
                    "status": "insufficient_positive_labels",
                    "positive_count": b["positive_count"],
                    "eligible_count": b["eligible_count"],
                    "unknown_excluded_count": b["unknown_excluded_count"],
                    "results": [],
                }
            )
            continue

        prep_a = prepare_chronological_dataset(
            feature_records=b["baseline_records"],
            schema_feature_columns=get_experimental_schema_columns(SCHEMA_SET_A_ID),
        )
        n_tr = len(prep_a.y_train)
        n_va = len(prep_a.y_val)
        n_te = len(prep_a.y_test)
        assert n_tr + n_va + n_te == b["eligible_count"]

        schema_results: list[dict[str, Any]] = []
        for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            X_full = b["matrices"][sch_id]
            X_tr, y_tr = X_full[:n_tr], b["y"][:n_tr]
            X_va, y_va = X_full[n_tr : n_tr + n_va], b["y"][n_tr : n_tr + n_va]
            X_te, y_te = X_full[n_tr + n_va :], b["y"][n_tr + n_va :]
            cw = compute_training_class_weights(y_tr)

            for mname in ("logistic_regression", "random_forest", "xgboost"):
                pipe = _build_sklearn_pipeline(
                    model_name=mname, scale_pos_weight=cw["scale_pos_weight"]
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
                    epochs=b["epochs"][n_tr + n_va :],
                    unknown_count=b["unknown_excluded_count"],
                    compute_ci=int(np.sum(y_te == 1)) >= 10,
                )
                schema_results.append(
                    {
                        "schema_id": sch_id,
                        "model_name": mname,
                        "frozen_threshold": thr,
                        "test_metrics": te_metrics,
                        "prediction_distribution": _prediction_distribution_stats(
                            te_p, threshold=thr
                        ),
                    }
                )
        rows.append(
            {
                "repository_id": repo_id,
                "language": b["ecosystem_language"],
                "status": "evaluated",
                "positive_count": b["positive_count"],
                "eligible_count": b["eligible_count"],
                "unknown_excluded_count": b["unknown_excluded_count"],
                "splits": prep_a.split_summaries,
                "results": schema_results,
            }
        )
    return rows


def run_cross_language_transfer_and_loro(
    *,
    bundles: dict[str, dict[str, Any]],
    models_out_dir: Path,
) -> dict[str, Any]:
    """Steps 7 & 8: Evaluate Sets A, B, C on Frozen Transfer, Py->TS, TS->Py, and 3-Repo LORO."""
    models_out_dir.mkdir(parents=True, exist_ok=True)
    directions: list[tuple[str, list[str], str, bool]] = [
        ("py_fastapi_to_py_httpx", ["fastapi"], "httpx", False),
        ("py_fastapi_to_ts_hono", ["fastapi"], "hono", True),
        ("py_cohort_to_ts_hono", ["fastapi", "httpx"], "hono", True),
        ("ts_hono_to_py_fastapi", ["hono"], "fastapi", True),
        ("ts_hono_to_py_httpx", ["hono"], "httpx", False),
        ("loro_excl_fastapi", ["httpx", "hono"], "fastapi", True),
        ("loro_excl_httpx", ["fastapi", "hono"], "httpx", True),
        ("loro_excl_hono", ["fastapi", "httpx"], "hono", False),
        ("diagnostic_fastapi_to_click", ["fastapi"], "click", False),
    ]

    evaluations: list[dict[str, Any]] = []
    saved_registry_entries: list[dict[str, Any]] = []

    for dir_name, train_ids, target_id, should_save in directions:
        train_bundles = [bundles[tid] for tid in train_ids]
        test_b = bundles[target_id]
        for sch_id in (SCHEMA_SET_A_ID, SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            for mname in ("logistic_regression", "random_forest", "xgboost"):
                save_path = (
                    models_out_dir / f"exp-p812-{dir_name}-{sch_id}-{mname}.joblib"
                    if (should_save and mname == "random_forest" and sch_id in (SCHEMA_SET_B_ID, SCHEMA_SET_C_ID))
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
                row["direction"] = dir_name
                row["diagnostic_only"] = target_id == "click"
                if target_id == "click":
                    row["diagnostic_note"] = (
                        "Diagnostic only: pallets/click contains only 2 SZZ positives (< 10)."
                    )
                evaluations.append(row)

                if save_path is not None and save_path.exists():
                    saved_registry_entries.append(
                        {
                            "model_id": save_path.stem,
                            "base_algorithm": mname,
                            "feature_schema_version": sch_id,
                            "training_repositories": train_ids,
                            "held_out_repository": target_id,
                            "target_language": test_b["ecosystem_language"],
                            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
                            "validation_strategy": "phase_8_12_cross_language",
                            "selected_threshold": row["frozen_threshold"],
                            "calibration_status": "uncalibrated",
                            "is_production_default": False,
                            "artifact_path": str(save_path),
                            "artifact_sha256": compute_sha256(save_path),
                            "evaluation_metrics": {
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
                        }
                    )

    return {
        "evaluations": evaluations,
        "saved_models": saved_registry_entries,
    }


def run_phase812_calibration_analysis(
    *,
    bundles: dict[str, dict[str, Any]],
    calibration_dir: Path,
) -> dict[str, Any]:
    """Fit Platt & Isotonic strictly on validation split for Set B & Set C RF models."""
    calibration_dir.mkdir(parents=True, exist_ok=True)
    reports: list[dict[str, Any]] = []

    configs = [
        ("fastapi_to_hono", bundles["fastapi"], bundles["hono"]),
        ("fastapi_to_httpx", bundles["fastapi"], bundles["httpx"]),
        ("hono_to_fastapi", bundles["hono"], bundles["fastapi"]),
    ]
    for cfg_name, tr_b, te_b in configs:
        sp = _train_val_split_indices(len(tr_b["y"]), tr_b["epochs"], train_ratio=0.85)
        for sch_id in (SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
            X_mat = tr_b["matrices"][sch_id]
            X_tr, y_tr = X_mat[:sp], tr_b["y"][:sp]
            X_va, y_va = X_mat[sp:], tr_b["y"][sp:]
            X_te, y_te = te_b["matrices"][sch_id], te_b["y"]

            cw = compute_training_class_weights(y_tr)
            pipe = _build_sklearn_pipeline(
                model_name="random_forest", scale_pos_weight=cw["scale_pos_weight"]
            )
            pipe.fit(X_tr, y_tr)
            p_va = np.clip(validate_probabilities(pipe.predict_proba(X_va)[:, 1]), 1e-6, 1.0 - 1e-6)
            p_te_raw = np.clip(validate_probabilities(pipe.predict_proba(X_te)[:, 1]), 1e-6, 1.0 - 1e-6)

            platt = LogisticRegression(C=1.0, solver="lbfgs")
            platt.fit(np.log(p_va / (1.0 - p_va)).reshape(-1, 1), y_va)
            p_te_platt = platt.predict_proba(
                np.log(p_te_raw / (1.0 - p_te_raw)).reshape(-1, 1)
            )[:, 1]

            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(p_va, y_va)
            p_te_iso = np.asarray(iso.predict(p_te_raw), dtype=np.float64)

            cal_path = calibration_dir / f"cal-{cfg_name}-{sch_id}.joblib"
            joblib.dump({"platt": platt, "isotonic": iso}, cal_path)

            def _summ(p_arr: np.ndarray) -> dict[str, Any]:
                brier = round(float(brier_score_loss(y_te, p_arr)), 6)
                n_bins = min(10, max(3, int(np.sum(y_te == 1))))
                try:
                    pt, pp = calibration_curve(y_te, p_arr, n_bins=n_bins, strategy="quantile")
                    ece = round(float(np.mean(np.abs(pt - pp))), 6) if len(pt) > 0 else None
                except ValueError:
                    ece = None
                return {
                    "brier_score": brier,
                    "mean_abs_bin_error": ece,
                    "mean_predicted_prob": round(float(np.mean(p_arr)), 6),
                    "observed_positive_rate": round(float(np.mean(y_te)), 6),
                }

            reports.append(
                {
                    "pair": cfg_name,
                    "schema_id": sch_id,
                    "fit_split": f"{tr_b['repository_id']}_validation_only",
                    "fit_samples": int(len(y_va)),
                    "fit_positives": int(np.sum(y_va == 1)),
                    "target_repository": te_b["repository_id"],
                    "target_samples": int(len(y_te)),
                    "target_positives": int(np.sum(y_te == 1)),
                    "uncalibrated": _summ(p_te_raw),
                    "platt_sigmoid": _summ(p_te_platt),
                    "isotonic": _summ(p_te_iso),
                }
            )
    return {"calibration_reports": reports}


def run_phase812_shap_stability(
    *,
    bundles: dict[str, dict[str, Any]],
    sample_size: int = 250,
    random_state: int = 42,
) -> dict[str, Any]:
    """Step 9: Compare global TreeSHAP feature & group importance across schemas and languages."""
    rng = np.random.default_rng(random_state)
    fast = bundles["fastapi"]
    sp = _train_val_split_indices(len(fast["y"]), fast["epochs"], train_ratio=0.85)

    schema_group_maps = {
        SCHEMA_SET_B_ID: {d["name"]: d["group"] for d in LANG_AGNOSTIC_SCHEMA_DEFINITIONS},
        SCHEMA_SET_C_ID: {d["name"]: d["group"] for d in LANG_AWARE_SCHEMA_DEFINITIONS},
    }

    outputs: dict[str, Any] = {}
    for sch_id in (SCHEMA_SET_B_ID, SCHEMA_SET_C_ID):
        cols = get_experimental_schema_columns(sch_id)
        group_map = schema_group_maps[sch_id]
        X_tr = fast["matrices"][sch_id][:sp]
        y_tr = fast["y"][:sp]
        cw = compute_training_class_weights(y_tr)
        pipe = _build_sklearn_pipeline(
            model_name="random_forest", scale_pos_weight=cw["scale_pos_weight"]
        )
        pipe.fit(X_tr, y_tr)

        bg_n = min(100, len(X_tr))
        explainer = ModelShapExplainer(
            model_name="random_forest",
            pipeline=pipe,
            base_feature_columns=cols,
            background_raw=X_tr[:bg_n],
        )

        # Quantify indicator vs base share on Hono directly
        per_repo: dict[str, Any] = {}
        rank_vectors: dict[str, list[float]] = {}
        top10_sets: dict[str, set[str]] = {}

        for repo_id in ("fastapi", "httpx", "hono"):
            X_full = bundles[repo_id]["matrices"][sch_id]
            if len(X_full) > sample_size:
                idx = np.sort(rng.choice(len(X_full), size=sample_size, replace=False))
                X_sub = X_full[idx]
            else:
                X_sub = X_full

            shap_res = explainer.explain_matrix(X_sub)
            sv = shap_res.shap_values_transformed
            n_base = len(cols)
            base_sv = sv[:, :n_base].copy()
            ind_abs = np.zeros(n_base, dtype=np.float64)
            for t_idx, b_idx in explainer.mapping.indicator_to_base_index.items():
                base_sv[:, b_idx] += sv[:, t_idx]
                ind_abs[b_idx] += np.mean(np.abs(sv[:, t_idx]))

            feat_rows: list[dict[str, Any]] = []
            group_totals: dict[str, float] = {}
            total_abs_all = 0.0
            for j, col in enumerate(cols):
                mabs = float(np.mean(np.abs(base_sv[:, j])))
                feat_rows.append(
                    {
                        "feature": col,
                        "group": group_map[col],
                        "mean_abs_shap": round(mabs, 8),
                        "mean_shap": round(float(np.mean(base_sv[:, j])), 8),
                        "indicator_share": round(float(ind_abs[j]), 8),
                    }
                )
                g = group_map[col]
                group_totals[g] = group_totals.get(g, 0.0) + mabs
                total_abs_all += mabs

            feat_rows.sort(key=lambda r: r["mean_abs_shap"], reverse=True)
            for idx_r, row in enumerate(feat_rows, start=1):
                row["rank"] = idx_r

            group_shares = {
                g: round(val / total_abs_all, 6) if total_abs_all > 0 else 0.0
                for g, val in sorted(group_totals.items(), key=lambda kv: -kv[1])
            }
            indicator_total_share = (
                round(float(np.sum(ind_abs)) / total_abs_all, 6)
                if total_abs_all > 0
                else 0.0
            )
            by_col = {r["feature"]: r["mean_abs_shap"] for r in feat_rows}
            rank_vectors[repo_id] = [by_col[c] for c in cols]
            top10_sets[repo_id] = {r["feature"] for r in feat_rows[:10]}
            per_repo[repo_id] = {
                "language": bundles[repo_id]["ecosystem_language"],
                "top10_features": feat_rows[:10],
                "group_importance_share": group_shares,
                "missingness_indicator_abs_share": indicator_total_share,
            }

        comparisons: list[dict[str, Any]] = []
        for target_id in ("httpx", "hono"):
            rho, p_val = spearmanr(rank_vectors["fastapi"], rank_vectors[target_id])
            ov = sorted(top10_sets["fastapi"] & top10_sets[target_id])
            comparisons.append(
                {
                    "repository_id": target_id,
                    "target_language": bundles[target_id]["ecosystem_language"],
                    "spearman_rank_correlation": round(float(rho), 4) if np.isfinite(rho) else 0.0,
                    "spearman_p_value": round(float(p_val), 6) if np.isfinite(p_val) else 1.0,
                    "top10_overlap_count": len(ov),
                    "shared_top10": ov,
                }
            )

        outputs[sch_id] = {
            "explainer_method": explainer.explainer_method,
            "per_repository": per_repo,
            "comparisons_vs_fastapi": comparisons,
        }

    return {
        "disclaimer": (
            "Experimental SHAP values explain fitted tree model behavior across feature sets and are not causal proof of defect causes."
        ),
        "schemas": outputs,
    }
