"""Classification, PR-curve, confusion matrix, and calibration metrics for imbalanced defect models."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)


def validate_probabilities(probs: np.ndarray) -> np.ndarray:
    """Ensure predicted positive-class probabilities are finite and within [0.0, 1.0]."""
    arr = np.asarray(probs, dtype=np.float64)
    if arr.ndim != 1:
        raise ValueError(f"Expected 1D probability array, got shape {arr.shape}.")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Predicted probabilities contain NaN or Inf values.")
    if np.any(arr < 0.0) or np.any(arr > 1.0):
        raise ValueError("Predicted probabilities fall outside [0.0, 1.0].")
    return arr


def evaluate_predictions(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    threshold: float,
    split_name: str = "evaluation",
    max_curve_points: int = 200,
) -> dict[str, Any]:
    """Compute imbalanced classification metrics, PR curve, and calibration summary."""
    y_t = np.asarray(y_true, dtype=np.int64)
    p = validate_probabilities(y_prob)
    if len(y_t) != len(p):
        raise ValueError("y_true and y_prob length mismatch.")
    if len(y_t) == 0:
        raise ValueError(f"Split '{split_name}' is empty; cannot compute metrics.")

    y_pred = (p >= float(threshold)).astype(np.int64)
    n_total = int(len(y_t))
    n_pos = int(np.sum(y_t == 1))
    n_neg = int(np.sum(y_t == 0))

    cm = confusion_matrix(y_t, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    fpr = (fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    specificity = (tn / (tn + fp)) if (tn + fp) > 0 else 0.0

    acc = float(accuracy_score(y_t, y_pred))
    prec = float(precision_score(y_t, y_pred, zero_division=0))
    rec = float(recall_score(y_t, y_pred, zero_division=0))
    f1 = float(f1_score(y_t, y_pred, zero_division=0))
    brier = float(brier_score_loss(y_t, p))

    reliability_warnings: list[str] = []
    if n_pos == 0 or n_neg == 0:
        roc_auc: float | None = None
        pr_auc: float | None = None
        pr_curve_data: dict[str, list[float]] = {
            "precision": [],
            "recall": [],
            "thresholds": [],
        }
        reliability_warnings.append(
            f"{split_name} lacks both classes (pos={n_pos}, neg={n_neg}); ROC-AUC and PR-AUC are undefined."
        )
    else:
        roc_auc = round(float(roc_auc_score(y_t, p)), 6)
        pr_auc = round(float(average_precision_score(y_t, p)), 6)
        prec_pts, rec_pts, thr_pts = precision_recall_curve(y_t, p)
        step = max(1, len(prec_pts) // max_curve_points)
        pr_curve_data = {
            "precision": [round(float(v), 6) for v in prec_pts[::step]],
            "recall": [round(float(v), 6) for v in rec_pts[::step]],
            "thresholds": [round(float(v), 6) for v in thr_pts[::step]],
        }
        if n_pos < 10:
            reliability_warnings.append(
                f"{split_name} has only {n_pos} positive examples (< 10); ROC-AUC, PR-AUC, and F1 carry high sampling variance."
            )

    calibration_reliable = n_pos >= 10 and n_neg >= 10
    if n_pos > 0 and n_neg > 0:
        n_bins = min(10, max(3, n_pos))
        try:
            prob_true, prob_pred = calibration_curve(y_t, p, n_bins=n_bins, strategy="quantile")
            ece = float(np.mean(np.abs(prob_true - prob_pred))) if len(prob_true) > 0 else None
            cal_bins = [
                {"mean_predicted_prob": round(float(pp), 6), "observed_positive_rate": round(float(pt), 6)}
                for pp, pt in zip(prob_pred, prob_true)
            ]
        except ValueError:
            ece = None
            cal_bins = []
    else:
        ece = None
        cal_bins = []

    if not calibration_reliable:
        reliability_warnings.append(
            f"Calibration reliability is limited on {split_name} (n_pos={n_pos} < 10)."
        )

    return {
        "split": split_name,
        "count": n_total,
        "positive_count": n_pos,
        "negative_count": n_neg,
        "threshold": round(float(threshold), 6),
        "accuracy": round(acc, 6),
        "precision": round(prec, 6),
        "recall": round(rec, 6),
        "f1_score": round(f1, 6),
        "specificity": round(specificity, 6),
        "false_positive_rate": round(float(fpr), 6),
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "brier_score": round(brier, 6),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "precision_recall_curve": pr_curve_data,
        "calibration": {
            "calibration_reliable": calibration_reliable,
            "mean_abs_bin_error": round(ece, 6) if ece is not None else None,
            "bins": cal_bins,
        },
        "reliability_warnings": reliability_warnings,
    }
