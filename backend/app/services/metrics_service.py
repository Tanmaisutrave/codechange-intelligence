"""Serves verified model evaluation metrics and global SHAP importance from saved artifacts."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import threading
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from storage.experimental_registry import ExperimentalModelRegistry

_METRICS_CACHE_LOCK = threading.RLock()


@lru_cache(maxsize=4)
def _build_cached_metrics_overview(
    models_dir_str: str,
    explainability_dir_str: str,
    mtimes_signature: tuple[int, ...],
) -> dict[str, Any]:
    _ = mtimes_signature
    models_dir = Path(models_dir_str)
    meta_path = models_dir / "model_metadata.json"
    comp_path = models_dir / "model_comparison.json"
    cfg_path = models_dir / "training_config.json"
    cm_path = models_dir / "confusion_matrices.json"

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
    imp_path = Path(explainability_dir_str) / "global_feature_importance.json"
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


def get_model_metrics_overview(settings: Settings) -> dict[str, Any]:
    """Load real Phase 8.6 model evaluation reports and Phase 8.7 global SHAP rankings."""
    models_dir = settings.artifacts_dir / "models"
    explain_dir = settings.artifacts_dir / "explainability"
    meta_path = models_dir / "model_metadata.json"
    comp_path = models_dir / "model_comparison.json"
    cfg_path = models_dir / "training_config.json"
    cm_path = models_dir / "confusion_matrices.json"
    imp_path = explain_dir / "global_feature_importance.json"

    required = (meta_path, comp_path, cfg_path, cm_path)
    for p in required:
        if not p.exists():
            raise AppError(
                code="model_metrics_unavailable",
                message="Saved model evaluation reports are not available.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    sig = tuple(
        p.stat().st_mtime_ns if p.exists() else 0
        for p in (*required, imp_path)
    )
    with _METRICS_CACHE_LOCK:
        return _build_cached_metrics_overview(str(models_dir), str(explain_dir), sig)


def _sanitize_cross_repo_payload(value: Any) -> Any:
    """Strip bulky curve point arrays and local filesystem paths from API payloads."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            if k in {"precision_recall_curve", "roc_curve"}:
                continue
            if k == "artifact_path":
                if isinstance(v, str) and v:
                    cleaned["artifact_filename"] = Path(v).name
                continue
            cleaned[k] = _sanitize_cross_repo_payload(v)
        return cleaned
    if isinstance(value, list):
        return [_sanitize_cross_repo_payload(item) for item in value]
    return value


def _load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def get_cross_repo_evaluation_overview(settings: Settings) -> dict[str, Any]:
    """Load Phase 8.11 experimental cross-repository evaluation and registry reports."""
    experiments_dir = settings.artifacts_dir / "experiments"
    summary_path = experiments_dir / "cross_repo_evaluation_summary.json"
    registry_doc = ExperimentalModelRegistry(experiments_dir).load_registry(sanitize_paths=True)

    summary_doc = _load_optional_json(summary_path)
    if summary_doc is None:
        return {
            "available": False,
            "generated_at_utc": None,
            "production_default_model": "random_forest",
            "auto_promote_experimental": False,
            "production_model": None,
            "dataset_cohort": None,
            "within_repository_temporal": [],
            "cross_repository_frozen_transfer": None,
            "leave_one_repository_out": None,
            "calibration_analysis": None,
            "domain_shift_analysis": None,
            "shap_stability_analysis": None,
            "experimental_registry": registry_doc
            or {
                "schema_version": "1.0",
                "production_default_model": "random_forest",
                "auto_promote_experimental": False,
                "models": [],
                "notes": [],
            },
            "message": "Cross-repository experimental evaluation artifacts have not been generated yet.",
        }

    cal_doc = _load_optional_json(experiments_dir / "calibration_analysis.json")
    drift_doc = _load_optional_json(experiments_dir / "domain_shift_analysis.json")
    shap_doc = _load_optional_json(experiments_dir / "shap_stability_analysis.json")

    sanitized_summary = _sanitize_cross_repo_payload(summary_doc)
    return {
        "available": True,
        "generated_at_utc": sanitized_summary.get("generated_at_utc"),
        "production_default_model": str(
            (registry_doc or {}).get("production_default_model")
            or (sanitized_summary.get("production_model") or {}).get("selected_model_name")
            or "random_forest"
        ),
        "auto_promote_experimental": False,
        "production_model": sanitized_summary.get("production_model"),
        "dataset_cohort": sanitized_summary.get("dataset_cohort"),
        "within_repository_temporal": sanitized_summary.get("within_repository_temporal", []),
        "cross_repository_frozen_transfer": sanitized_summary.get(
            "cross_repository_frozen_transfer"
        ),
        "leave_one_repository_out": sanitized_summary.get("leave_one_repository_out"),
        "calibration_analysis": _sanitize_cross_repo_payload(cal_doc) if cal_doc else None,
        "domain_shift_analysis": _sanitize_cross_repo_payload(drift_doc) if drift_doc else None,
        "shap_stability_analysis": _sanitize_cross_repo_payload(shap_doc) if shap_doc else None,
        "experimental_registry": _sanitize_cross_repo_payload(registry_doc)
        if registry_doc
        else None,
        "message": None,
    }


def get_cross_language_evaluation_overview(settings: Settings) -> dict[str, Any]:
    """Load Phase 8.12 experimental cross-language evaluation and robustness reports."""
    p812_dir = settings.artifacts_dir / "experiments" / "phase_8_12"
    summary_path = p812_dir / "evaluations" / "phase812_evaluation_summary.json"
    registry_doc = ExperimentalModelRegistry(p812_dir).load_registry(sanitize_paths=True)

    summary_doc = _load_optional_json(summary_path)
    if summary_doc is None:
        return {
            "available": False,
            "generated_at_utc": None,
            "production_default_model": "random_forest",
            "production_threshold": 0.70,
            "auto_promote_experimental": False,
            "production_model_status": None,
            "supported_languages": [],
            "parser_capabilities": None,
            "feature_schemas": None,
            "dataset_summary": [],
            "frozen_production_transfer": None,
            "within_repository_comparison": [],
            "missing_feature_ablation": None,
            "cross_language_transfer_and_loro": None,
            "per_language_summary": None,
            "calibration_summary": None,
            "shap_stability": None,
            "experimental_registry": registry_doc
            or {
                "schema_version": "1.0",
                "production_default_model": "random_forest",
                "auto_promote_experimental": False,
                "models": [],
                "notes": [],
            },
            "baseline_integrity": None,
            "message": "Phase 8.12 cross-language experimental artifacts have not been generated yet.",
        }

    cal_doc = _load_optional_json(p812_dir / "calibration" / "phase812_calibration_summary.json")
    shap_doc = _load_optional_json(p812_dir / "explainability" / "phase812_shap_stability.json")
    integrity_doc = _load_optional_json(p812_dir / "reports" / "baseline_integrity_verification.json")

    sanitized_summary = _sanitize_cross_repo_payload(summary_doc)
    prod_status = sanitized_summary.get("production_model_status") or {}
    return {
        "available": True,
        "generated_at_utc": sanitized_summary.get("generated_at_utc"),
        "production_default_model": str(
            prod_status.get("production_default_model") or "random_forest"
        ),
        "production_threshold": float(prod_status.get("production_threshold") or 0.70),
        "auto_promote_experimental": False,
        "production_model_status": prod_status,
        "supported_languages": sanitized_summary.get("supported_languages", []),
        "parser_capabilities": sanitized_summary.get("parser_capabilities"),
        "feature_schemas": sanitized_summary.get("feature_schemas"),
        "dataset_summary": sanitized_summary.get("dataset_summary", []),
        "frozen_production_transfer": sanitized_summary.get("frozen_production_transfer"),
        "within_repository_comparison": sanitized_summary.get(
            "within_repository_comparison", []
        ),
        "missing_feature_ablation": sanitized_summary.get("missing_feature_ablation"),
        "cross_language_transfer_and_loro": sanitized_summary.get(
            "cross_language_transfer_and_loro"
        ),
        "per_language_summary": sanitized_summary.get("per_language_summary"),
        "calibration_summary": _sanitize_cross_repo_payload(cal_doc) if cal_doc else None,
        "shap_stability": _sanitize_cross_repo_payload(shap_doc) if shap_doc else None,
        "experimental_registry": _sanitize_cross_repo_payload(registry_doc)
        if registry_doc
        else None,
        "baseline_integrity": _sanitize_cross_repo_payload(integrity_doc)
        if integrity_doc
        else None,
        "message": None,
    }
