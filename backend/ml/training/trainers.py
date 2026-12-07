"""Reproducible classification model definitions and training wrappers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline

from ml.preprocessing.dataset_prep import (
    build_linear_preprocessor,
    build_tree_preprocessor,
)


@dataclass(slots=True)
class ModelSpec:
    name: str
    display_name: str
    available: bool
    reason: str | None
    hyperparameters: dict[str, Any]
    pipeline: Pipeline | None


def check_xgboost_availability() -> tuple[bool, str | None, str | None]:
    """Check whether xgboost is importable and return ``(available, version, reason)``."""
    try:
        import xgboost as xgb  # type: ignore[import-not-found]

        return True, str(getattr(xgb, "__version__", "unknown")), None
    except Exception as exc:
        return False, None, f"xgboost unavailable: {exc}"


def build_model_specs(
    *,
    scale_pos_weight: float,
    random_state: int = 42,
) -> list[ModelSpec]:
    """Build reproducible candidate pipelines for Phase 8.6."""
    lr_params = {
        "C": 0.5,
        "max_iter": 2000,
        "class_weight": "balanced",
        "solver": "lbfgs",
        "random_state": random_state,
    }
    lr_pipe = Pipeline(
        steps=[
            ("preprocess", build_linear_preprocessor()),
            ("classifier", LogisticRegression(**lr_params)),
        ]
    )

    rf_params = {
        "n_estimators": 300,
        "max_depth": 10,
        "min_samples_leaf": 5,
        "class_weight": "balanced_subsample",
        "random_state": random_state,
        "n_jobs": 4,
    }
    rf_pipe = Pipeline(
        steps=[
            ("preprocess", build_tree_preprocessor()),
            ("classifier", RandomForestClassifier(**rf_params)),
        ]
    )

    specs: list[ModelSpec] = [
        ModelSpec(
            name="logistic_regression",
            display_name="Logistic Regression (Baseline)",
            available=True,
            reason=None,
            hyperparameters=lr_params,
            pipeline=lr_pipe,
        ),
        ModelSpec(
            name="random_forest",
            display_name="Random Forest",
            available=True,
            reason=None,
            hyperparameters=rf_params,
            pipeline=rf_pipe,
        ),
    ]

    xgb_ok, xgb_ver, xgb_reason = check_xgboost_availability()
    if xgb_ok:
        import xgboost as xgb

        xgb_params = {
            "n_estimators": 250,
            "max_depth": 4,
            "learning_rate": 0.05,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "min_child_weight": 3,
            "scale_pos_weight": float(scale_pos_weight),
            "eval_metric": "aucpr",
            "random_state": random_state,
            "n_jobs": 4,
        }
        xgb_pipe = Pipeline(
            steps=[
                ("preprocess", build_tree_preprocessor()),
                ("classifier", xgb.XGBClassifier(**xgb_params)),
            ]
        )
        specs.append(
            ModelSpec(
                name="xgboost",
                display_name=f"XGBoost ({xgb_ver})",
                available=True,
                reason=None,
                hyperparameters=xgb_params,
                pipeline=xgb_pipe,
            )
        )
    else:
        specs.append(
            ModelSpec(
                name="xgboost",
                display_name="XGBoost",
                available=False,
                reason=xgb_reason or "xgboost dependency not installed",
                hyperparameters={},
                pipeline=None,
            )
        )

    return specs


def evaluate_inner_temporal_cv(
    spec: ModelSpec,
    X_train: np.ndarray,
    y_train: np.ndarray,
    *,
    n_splits: int = 3,
    scale_pos_weight: float = 1.0,
    random_state: int = 42,
) -> dict[str, Any]:
    """Expanding-window temporal CV strictly inside X_train as supporting stability diagnostic."""
    if not spec.available or len(X_train) < 30 or int(np.sum(y_train == 1)) < 6:
        return {
            "computed": False,
            "fold_pr_aucs": [],
            "mean_pr_auc": None,
            "reason": "Too few samples or positive examples inside training split for expanding temporal CV.",
        }

    splitter = TimeSeriesSplit(n_splits=n_splits)
    fold_scores: list[float] = []

    for tr_idx, va_idx in splitter.split(X_train):
        y_f_tr = y_train[tr_idx]
        y_f_va = y_train[va_idx]
        if len(np.unique(y_f_tr)) < 2 or len(np.unique(y_f_va)) < 2:
            continue

        n_pos_f = int(np.sum(y_f_tr == 1))
        n_neg_f = int(np.sum(y_f_tr == 0))
        spw_f = (n_neg_f / n_pos_f) if n_pos_f > 0 else scale_pos_weight
        fold_specs = {
            s.name: s
            for s in build_model_specs(scale_pos_weight=spw_f, random_state=random_state)
        }
        fold_pipe = fold_specs[spec.name].pipeline
        assert fold_pipe is not None
        fold_pipe.fit(X_train[tr_idx], y_f_tr)
        probs = fold_pipe.predict_proba(X_train[va_idx])[:, 1]
        fold_scores.append(round(float(average_precision_score(y_f_va, probs)), 6))

    if not fold_scores:
        return {
            "computed": False,
            "fold_pr_aucs": [],
            "mean_pr_auc": None,
            "reason": "No expanding fold contained both positive and negative classes.",
        }

    return {
        "computed": True,
        "fold_pr_aucs": fold_scores,
        "mean_pr_auc": round(float(np.mean(fold_scores)), 6),
        "reason": None,
    }
