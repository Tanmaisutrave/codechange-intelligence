"""Serves verified model evaluation metrics and global SHAP importance from saved artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError


def get_model_metrics_overview(settings: Settings) -> dict[str, Any]:
    """Load real Phase 8.6 model evaluation reports and Phase 8.7 global SHAP rankings."""
    models_dir = settings.artifacts_dir / "models"
    meta_path = models_dir / "model_metadata.json"
    comp_path = models_dir / "model_comparison.json"
    cfg_path = models_dir / "training_config.json"
    cm_path = models_dir / "confusion_matrices.json"

    for p in (meta_path, comp_path, cfg_path, cm_path):
        if not p.exists():
            raise AppError(
                code="model_metrics_unavailable",
                message="Saved model evaluation reports are not available.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    comp = json.loads(comp_path.read_text(encoding="utf-8"))
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cms = json.loads(cm_path.read_text(encoding="utf-8"))

    # Strip local filesystem artifact_path before sending over API
    sanitized_models: list[dict[str, Any]] = []
    for m in comp.get("models", []):
        entry = dict(m)
        entry.pop("artifact_path", None)
        sanitized_models.append(entry)

    global_imp: list[dict[str, Any]] = []
    imp_path = settings.artifacts_dir / "explainability" / "global_feature_importance.json"
    if imp_path.exists():
        imp_doc = json.loads(imp_path.read_text(encoding="utf-8"))
        global_imp = list(imp_doc.get("primary_ranking", []))

    label_policy = cfg.get("label_policy", {})
    return {
        "repository_id": str(meta["repository_id"]),
        "selected_model_name": str(meta["selected_model_name"]),
        "selected_model_display_name": str(meta["selected_model_display_name"]),
        "model_version": str(meta.get("model_version") or "0.1.0"),
        "selected_threshold": float(meta["selected_threshold"]),
        "trained_at_utc": str(meta["trained_at_utc"]),
        "feature_count": int(meta["feature_count"]),
        "probability_calibrated": False,
        "splits": cfg.get("splits", {}),
        "unknown_excluded_count": int(label_policy.get("unknown_excluded_count", 0)),
        "models": sanitized_models,
        "confusion_matrices": cms,
        "global_feature_importance": global_imp,
        "limitations": [
            "Trained solely on fastapi/fastapi commit history; do not claim cross-repository generalization.",
            "Validation split contains only 4 positive commits, creating threshold tuning variance despite 0.972 test ROC-AUC.",
            "Negative class labels (0) represent >= 180-day proxy negatives from Refined SZZ, not proof of defect absence.",
            "Random Forest probabilities are class-weighted tree vote proportions rather than Platt/isotonic calibrated probabilities.",
        ],
    }
