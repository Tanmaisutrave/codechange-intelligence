"""Opt-in experimental multi-language prediction service (strictly isolated from production)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.core.config import Settings
from app.core.security import validate_repo_id
from app.ml.cross_language_features import SCHEMA_SET_B_ID, SCHEMA_SET_C_ID
from app.ml.language_parsers import ParserRegistry
from app.ml.multi_language_inference import (
    build_multi_language_inference_features,
    run_experimental_pipeline_prediction,
)
from app.services.prediction_service import _resolve_commit_record
from ml.preprocessing.dataset_prep import load_jsonl
from storage.experimental_registry import ExperimentalModelRegistry


@lru_cache(maxsize=2)
def _cached_parser_capabilities() -> dict[str, dict[str, Any]]:
    with ParserRegistry() as preg:
        return preg.capability_summary()


def list_experimental_models(settings: Settings) -> dict[str, Any]:
    """Return Phase 8.13 registered experimental models, supported schemas, and parser status."""
    exp_dir = settings.artifacts_dir / "experiments" / "phase_8_13"
    registry = ExperimentalModelRegistry(exp_dir)
    reg_doc = registry.load_registry(sanitize_paths=True)
    parser_caps = _cached_parser_capabilities()

    if reg_doc is None or not reg_doc.get("models"):
        return {
            "available": False,
            "auto_promote_experimental": False,
            "production_default_model": "random_forest",
            "production_threshold": 0.70,
            "supported_schemas": [SCHEMA_SET_B_ID, SCHEMA_SET_C_ID],
            "parser_capabilities": parser_caps,
            "models": [],
            "message": "No Phase 8.13 experimental models are registered yet.",
        }

    models_out: list[dict[str, Any]] = []
    for raw in reg_doc.get("models", []):
        row = dict(raw)
        row.setdefault("model_version", "0.1.0-exp")
        row.setdefault("supported_languages", ["Python", "JavaScript", "TypeScript", "Java", "Go"])
        row.setdefault("experimental_status", "experimental_opt_in")
        row["is_production_default"] = False
        models_out.append(row)

    return {
        "available": True,
        "auto_promote_experimental": False,
        "production_default_model": str(reg_doc.get("production_default_model") or "random_forest"),
        "production_threshold": 0.70,
        "supported_schemas": [SCHEMA_SET_B_ID, SCHEMA_SET_C_ID],
        "parser_capabilities": parser_caps,
        "models": models_out,
        "message": None,
    }


def predict_experimental_commit(
    *,
    repository_id: str,
    commit_sha: str | None,
    experimental_model_id: str,
    feature_schema_version: str,
    settings: Settings,
) -> dict[str, Any]:
    """Run opt-in experimental prediction for a commit without touching production state."""
    clean_repo = validate_repo_id(repository_id)
    exp_dir = settings.artifacts_dir / "experiments" / "phase_8_13"
    registry = ExperimentalModelRegistry(exp_dir)

    model_entry, verified_artifact_path = registry.get_model_entry(
        experimental_model_id,
        expected_schema=feature_schema_version,
        verify_checksum=True,
    )

    target_commit, commits_history, paths = _resolve_commit_record(
        repo_id=clean_repo, commit_sha=commit_sha, settings=settings
    )

    traces_path = paths.proc_dir / "szz_traces.jsonl"
    fixes_path = paths.proc_dir / "verified_bug_fixes.jsonl"
    traces = load_jsonl(traces_path) if traces_path.exists() else []
    fixes = load_jsonl(fixes_path) if fixes_path.exists() else []
    verified_fixes = {
        str(f["commit_sha"])
        for f in fixes
        if f.get("verification_status") == "verified" and f.get("commit_sha")
    }

    # Feature computation and prediction are fully per-request (no shared mutable
    # state between requests).  Pipeline loading is handled by the thread-safe
    # experimental_model_cache, so the global lock is no longer needed here.
    feat_res = build_multi_language_inference_features(
        target_commit=target_commit,
        commits_history=commits_history,
        repo_dir=paths.repo_dir if paths.repo_dir.exists() else None,
        feature_schema_version=feature_schema_version,
        traces=traces,
        verified_fix_shas=verified_fixes,
    )
    pred = run_experimental_pipeline_prediction(
        model_entry=model_entry,
        artifact_path=verified_artifact_path,
        feature_result=feat_res,
    )

    cal_status = pred["calibration_status"]
    if cal_status in {"platt_sigmoid", "isotonic"}:
        cal_note = (
            f"Scores calibrated post-hoc via {cal_status} fit on validation data; "
            "represents experimental statistical estimate, not a guarantee of defect presence."
        )
    else:
        cal_note = (
            "Uncalibrated tree-vote risk score (calibration_status=uncalibrated); "
            "useful for experimental ranking rather than calibrated probability or defect guarantee."
        )

    exp_warning = (
        f"Experimental opt-in prediction using '{model_entry['model_id']}' "
        f"({feature_schema_version}). Production inference remains pinned to FastAPI random_forest @ 0.70."
    )

    eval_context = {
        "training_repositories": model_entry.get("training_repositories", []),
        "training_time_range": model_entry.get("training_time_range"),
        "supported_languages": model_entry.get("supported_languages", []),
        "validation_metrics": model_entry.get("validation_metrics", {}),
        "evaluation_metrics": model_entry.get("evaluation_metrics", {}),
        "evaluation_dataset_identifiers": model_entry.get("evaluation_dataset_identifiers", []),
        "experimental_status": model_entry.get("experimental_status", "experimental_opt_in"),
    }

    return {
        "repository_id": clean_repo,
        "commit_sha": target_commit.commit_sha,
        "experimental_model_id": str(model_entry["model_id"]),
        "model_version": str(model_entry.get("model_version") or "0.1.0-exp"),
        "feature_schema_version": feature_schema_version,
        "predicted_risk_score": pred["predicted_risk_score"],
        "risk_category": pred["risk_category"],
        "classification_result": pred["classification_result"],
        "predicted_class": pred["predicted_class"],
        "prediction_threshold": pred["prediction_threshold"],
        "calibration_status": cal_status,
        "probability_calibrated": pred["probability_calibrated"],
        "calibration_note": cal_note,
        "prediction_timestamp": pred["prediction_timestamp"],
        "language_composition": feat_res.language_composition,
        "parser_coverage": feat_res.parser_coverage,
        "missing_feature_count": feat_res.quality_metadata["missing_feature_count"],
        "missing_features": feat_res.quality_metadata["missing_features"],
        "unsupported_language_count": feat_res.quality_metadata["unsupported_language_file_count"],
        "feature_count_used": feat_res.quality_metadata["feature_count_expected"],
        "artifact_checksum_sha256": str(model_entry.get("artifact_sha256") or ""),
        "inadequate_feature_coverage": feat_res.quality_metadata["inadequate_feature_coverage"],
        "experimental_only": True,
        "is_production_default": False,
        "experimental_warning": exp_warning,
        "quality_warnings": feat_res.quality_metadata["warnings"],
        "evaluation_context": eval_context,
    }
