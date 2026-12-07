"""Validation-only decision threshold selection (never touches test set)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, fbeta_score, precision_score, recall_score

from ml.evaluation.metrics import validate_probabilities


def select_validation_threshold(
    y_val: np.ndarray,
    val_probs: np.ndarray,
    *,
    max_fpr: float = 0.30,
) -> dict[str, Any]:
    """Compare candidate probability thresholds strictly on validation predictions.

    Objective prioritizes catching risky commits with controlled false-positive
    volume: maximizes F1 subject to ``false_positive_rate <= max_fpr`` and
    ``recall > 0``, with transparent fallback if sparse positives require relaxing
    ``max_fpr`` or defaulting to a documented quantile threshold.
    """
    y_t = np.asarray(y_val, dtype=np.int64)
    probs = validate_probabilities(val_probs)

    n_pos = int(np.sum(y_t == 1))
    n_neg = int(np.sum(y_t == 0))
    if n_pos == 0 or n_neg == 0:
        return {
            "selected_threshold": 0.5,
            "selection_rule": "fallback_insufficient_validation_classes",
            "warning": f"Validation split lacks both classes (pos={n_pos}, neg={n_neg}); defaulted threshold to 0.5.",
            "candidates_evaluated": [],
        }

    # Combine fixed grid points with empirical validation probability quantiles.
    fixed_grid = np.linspace(0.05, 0.90, 18)
    quantile_grid = np.quantile(probs, np.linspace(0.50, 0.995, 25))
    raw_candidates = sorted(
        {
            round(float(t), 4)
            for t in np.concatenate([fixed_grid, quantile_grid])
            if 0.01 <= float(t) <= 0.99
        }
    )

    evaluated: list[dict[str, Any]] = []
    for thr in raw_candidates:
        pred = (probs >= thr).astype(np.int64)
        cm = confusion_matrix(y_t, pred, labels=[0, 1])
        tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
        fpr = (fp / (fp + tn)) if (fp + tn) > 0 else 0.0
        prec = float(precision_score(y_t, pred, zero_division=0))
        rec = float(recall_score(y_t, pred, zero_division=0))
        f1 = float(f1_score(y_t, pred, zero_division=0))
        f2 = float(fbeta_score(y_t, pred, beta=2.0, zero_division=0))
        evaluated.append(
            {
                "threshold": thr,
                "precision": round(prec, 6),
                "recall": round(rec, 6),
                "f1_score": round(f1, 6),
                "f2_score": round(f2, 6),
                "false_positive_rate": round(float(fpr), 6),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
            }
        )

    feasible = [
        c for c in evaluated if c["recall"] > 0.0 and c["false_positive_rate"] <= max_fpr
    ]
    if feasible:
        chosen = max(
            feasible,
            key=lambda c: (c["f1_score"], c["recall"], -c["false_positive_rate"]),
        )
        rule = f"max_f1_subject_to_fpr_le_{max_fpr}"
    else:
        positive_recall = [c for c in evaluated if c["recall"] > 0.0]
        if positive_recall:
            chosen = max(
                positive_recall,
                key=lambda c: (c["f1_score"], -c["false_positive_rate"], c["recall"]),
            )
            rule = "fallback_max_f1_without_fpr_cap"
        else:
            chosen = min(evaluated, key=lambda c: c["threshold"])
            rule = "fallback_lowest_candidate_threshold"

    return {
        "selected_threshold": float(chosen["threshold"]),
        "selection_rule": rule,
        "selected_validation_metrics": chosen,
        "warning": (
            f"Validation contains only {n_pos} positive samples (< 10); selected threshold carries sampling uncertainty."
            if n_pos < 10
            else None
        ),
        "candidates_evaluated": evaluated,
    }
