"""Prediction, commit analysis, and persistence service for Phase 8.8."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import threading
from typing import Any
import uuid

from fastapi import status
import joblib
import numpy as np

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    resolve_safe_subpath,
    validate_commit_sha,
    validate_repo_id,
)
from app.services.repository_index_service import (
    ResolvedRepositoryPaths,
    _load_indexed_commit_sha_map,
    _load_indexed_commits,
    build_domain_warning,
    get_indexed_repository,
    resolve_repository_paths,
)
from ml.explainability.feature_mapping import raw_dict_to_matrix
from ml.features.inference_builder import (
    build_inference_features_for_commit,
    extract_single_commit_record,
)
from ml.preprocessing.dataset_prep import load_jsonl
from storage.history_store import AnalysisHistoryStore

logger = logging.getLogger("codechange.prediction")
_BUNDLE_LOCK = threading.RLock()


def classify_risk_category(prob: float, threshold: float) -> tuple[str, int, str]:
    """Map risk probability to a documented tier consistent with selected threshold."""
    predicted_class = 1 if prob >= threshold else 0
    if prob >= max(0.85, threshold):
        category = "Critical"
    elif prob >= threshold:
        category = "High"
    elif prob >= 0.35:
        category = "Medium"
    else:
        category = "Low"
    cls_label = "defect_risk_elevated" if predicted_class == 1 else "below_threshold"
    return category, predicted_class, cls_label


class LoadedPredictionBundle:
    """Cached saved model pipeline, feature column contract, and threshold metadata."""

    def __init__(self, models_dir: Path) -> None:
        meta_path = models_dir / "model_metadata.json"
        cols_path = models_dir / "feature_columns.json"
        model_path = models_dir / "selected_model_pipeline.joblib"

        for p in (meta_path, cols_path, model_path):
            if not p.exists():
                raise AppError(
                    code="model_artifacts_unavailable",
                    message="Trained model artifacts are not available for inference.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        cols_doc = json.loads(cols_path.read_text(encoding="utf-8"))

        self.model_name = str(meta["selected_model_name"])
        self.model_version = str(meta.get("model_version") or "0.1.0")
        self.selected_threshold = float(meta["selected_threshold"])
        self.feature_columns: list[str] = list(cols_doc["feature_columns"])
        self.pipeline = joblib.load(model_path)

        clf = self.pipeline.named_steps["classifier"]
        classes = list(getattr(clf, "classes_", [0, 1]))
        if 1 not in classes:
            raise AppError(
                code="invalid_model_classes",
                message="Loaded model does not support positive defect class 1.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        self.pos_class_idx = classes.index(1)

        # Model uses class-weighted tree vote proportions, not Platt/isotonic calibration.
        self.probability_calibrated = False
        self.calibration_note = (
            "Model outputs tree-vote proportions under class_weight='balanced_subsample' "
            "(uncalibrated; threshold tuned on validation)."
        )


@lru_cache(maxsize=2)
def _get_prediction_bundle(models_dir_str: str) -> LoadedPredictionBundle:
    return LoadedPredictionBundle(Path(models_dir_str))


@lru_cache(maxsize=4)
def _load_indexed_features_map(features_jsonl_str: str) -> dict[str, dict[str, Any]]:
    path = Path(features_jsonl_str)
    if not path.exists():
        return {}
    rows = load_jsonl(path)
    return {str(r["commit_sha"]).lower(): r for r in rows if "commit_sha" in r}


def _resolve_commit_record(
    *,
    repo_id: str,
    commit_sha: str | None,
    settings: Settings,
) -> tuple[Any, list[Any], ResolvedRepositoryPaths]:
    paths = resolve_repository_paths(repo_id, settings)
    if not paths.is_baseline_corpus and paths.indexing_status != "ready":
        raise AppError(
            code="repository_not_ready",
            message=(
                f"Repository '{paths.repository_id}' indexing status is '{paths.indexing_status}'. "
                "Predictions become available once indexing reaches 'ready'."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )
    if not paths.commits_jsonl.exists():
        raise AppError(
            code="repository_not_ready",
            message=f"Commit index for repository '{paths.repository_id}' is not ready yet.",
            status_code=status.HTTP_409_CONFLICT,
        )
    with _BUNDLE_LOCK:
        commits_history = _load_indexed_commits(str(paths.commits_jsonl))
        sha_map = _load_indexed_commit_sha_map(str(paths.commits_jsonl))
    if not commits_history:
        raise AppError(
            code="repository_empty",
            message=f"Repository '{paths.repository_id}' has no extracted commits.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if commit_sha is None:
        return commits_history[0], commits_history, paths

    clean = validate_commit_sha(commit_sha, require_full_40=False)

    exact = sha_map.get(clean)
    if exact is not None:
        return exact, commits_history, paths

    if len(clean) < 40:
        prefix_matches = [c for c in commits_history if c.commit_sha.lower().startswith(clean)]
        if len(prefix_matches) == 1:
            return prefix_matches[0], commits_history, paths
        if len(prefix_matches) > 1:
            raise AppError(
                code="ambiguous_commit_sha",
                message=f"SHA prefix '{clean}' matches multiple commits.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    # Attempt direct Git extraction if repo directory exists and SHA is full 40-char
    if len(clean) == 40 and paths.repo_dir.exists():
        extracted = extract_single_commit_record(
            paths.repo_dir, clean, repository_id=paths.repository_id
        )
        if extracted is not None:
            return extracted, commits_history, paths

    raise AppError(
        code="commit_not_found",
        message=f"Commit '{clean}' was not found in repository '{paths.repository_id}'.",
        status_code=status.HTTP_404_NOT_FOUND,
    )


def _compute_features_for_commit(
    *,
    paths: ResolvedRepositoryPaths,
    target_commit: Any,
    commits_history: list[Any],
    bundle: LoadedPredictionBundle,
) -> tuple[dict[str, Any], list[str], str, str]:
    """Return ``(features_dict, missing_features, validation_status, inference_source)``.

    Strictly validates feature schema and never uses labels or future commit info.
    """
    with _BUNDLE_LOCK:
        feat_map = _load_indexed_features_map(str(paths.features_jsonl))
    indexed_rec = feat_map.get(target_commit.commit_sha.lower())

    if indexed_rec is not None:
        raw_feats = indexed_rec.get("features")
        if not isinstance(raw_feats, dict):
            raise AppError(
                code="invalid_feature_schema",
                message="Indexed commit record lacks valid 'features' mapping.",
                status_code=422,
            )
        missing_cols = [c for c in bundle.feature_columns if c not in raw_feats]
        if missing_cols:
            raise AppError(
                code="invalid_feature_schema",
                message=f"Feature schema mismatch: missing {len(missing_cols)} expected column(s).",
                status_code=422,
            )
        ordered = {c: raw_feats[c] for c in bundle.feature_columns}
        missing_vals = [c for c, v in ordered.items() if v is None]
        status_str = "valid_with_nullable_features" if missing_vals else "valid"
        return ordered, missing_vals, status_str, "indexed_point_in_time_features"

    if not paths.repo_dir.exists():
        raise AppError(
            code="repository_git_unavailable",
            message=(
                f"Cloned Git repository for '{paths.repository_id}' is unavailable "
                "for online feature extraction."
            ),
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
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

    inf_res = build_inference_features_for_commit(
        target_commit=target_commit,
        commits_history=commits_history,
        repo_dir=paths.repo_dir,
        expected_feature_columns=bundle.feature_columns,
        traces=traces,
        verified_fix_shas=verified_fixes,
    )
    return (
        inf_res.features,
        inf_res.missing_features,
        inf_res.feature_validation_status,
        "online_point_in_time_git_inference",
    )


def _build_feature_availability_note(
    features: dict[str, Any], *, is_external: bool
) -> str | None:
    notes: list[str] = []
    py_analyzed = features.get("ast_py_files_analyzed")
    if py_analyzed is not None and int(py_analyzed) == 0:
        notes.append(
            "Commit has 0 analyzed pre-commit Python files; AST complexity features remain null without fabrication."
        )
    churn = int(features.get("total_churn") or 0)
    fcount = int(features.get("files_changed") or 0)
    if is_external and (churn > 2000 or fcount > 50):
        notes.append(
            f"Distribution shift notice: commit scale (churn={churn}, files={fcount}) exceeds typical FastAPI baseline ranges."
        )
    return " ".join(notes) if notes else None


def predict_commit_risk(
    *,
    repository_id: str,
    commit_sha: str | None,
    settings: Settings,
    record_history: bool = True,
) -> tuple[dict[str, Any], Any]:
    """Run real ML defect risk inference for one commit and optionally persist history."""
    repo_id = validate_repo_id(repository_id)
    target_commit, commits_history, paths = _resolve_commit_record(
        repo_id=repo_id, commit_sha=commit_sha, settings=settings
    )
    with _BUNDLE_LOCK:
        bundle = _get_prediction_bundle(str(settings.artifacts_dir / "models"))

    features, missing_features, val_status, inf_source = _compute_features_for_commit(
        paths=paths,
        target_commit=target_commit,
        commits_history=commits_history,
        bundle=bundle,
    )

    try:
        X = raw_dict_to_matrix(features, bundle.feature_columns)
    except ValueError as exc:
        raise AppError(
            code="invalid_feature_values",
            message=f"Invalid feature value encountered during inference: {exc}",
            status_code=422,
        ) from exc

    probs = bundle.pipeline.predict_proba(X)[:, bundle.pos_class_idx]
    prob = float(np.clip(probs[0], 0.0, 1.0))
    risk_category, predicted_class, cls_label = classify_risk_category(
        prob, bundle.selected_threshold
    )
    now_dt = datetime.now(timezone.utc)
    is_external = not paths.is_baseline_corpus
    domain_status = (
        "experimental_cross_repository" if is_external else "in_domain_baseline"
    )
    domain_warning = build_domain_warning(
        is_baseline_corpus=paths.is_baseline_corpus,
        feature_availability=(paths.registry_entry or {}).get("feature_availability"),
    )
    avail_note = _build_feature_availability_note(features, is_external=is_external)

    prediction = {
        "commit_sha": target_commit.commit_sha,
        "repository_id": repo_id,
        "risk_probability": round(prob, 8),
        "risk_category": risk_category,
        "classification_result": cls_label,
        "predicted_class": predicted_class,
        "model_name": bundle.model_name,
        "model_version": bundle.model_version,
        "threshold_used": bundle.selected_threshold,
        "probability_calibrated": bundle.probability_calibrated,
        "calibration_note": bundle.calibration_note,
        "prediction_timestamp": now_dt,
        "feature_validation_status": val_status,
        "feature_count_used": len(bundle.feature_columns),
        "missing_feature_count": len(missing_features),
        "missing_features": missing_features,
        "inference_source": inf_source,
        "is_external_repository": is_external,
        "model_domain_status": domain_status,
        "domain_warning": domain_warning,
        "feature_availability_note": avail_note,
    }

    if record_history:
        headline = (
            target_commit.message.splitlines()[0][:140]
            if target_commit.message
            else ""
        )
        store = AnalysisHistoryStore(settings.storage_dir / "analysis_history.jsonl")
        store.append_record(
            {
                "analysis_id": f"anl-{uuid.uuid4().hex[:10]}",
                "repository_id": repo_id,
                "commit_sha": target_commit.commit_sha,
                "short_sha": target_commit.commit_sha[:10],
                "commit_timestamp_utc": target_commit.author_timestamp_iso,
                "author_name": target_commit.author_name,
                "message_headline": headline,
                "risk_probability": round(prob, 8),
                "risk_category": risk_category,
                "predicted_class": predicted_class,
                "threshold_used": bundle.selected_threshold,
                "model_name": bundle.model_name,
                "model_version": bundle.model_version,
                "probability_calibrated": bundle.probability_calibrated,
                "explanation_available": True,
                "analyzed_at_utc": now_dt.isoformat(),
                "is_external_repository": is_external,
                "model_domain_status": domain_status,
            }
        )

    return prediction, target_commit


def analyze_repository_commit(
    *,
    repository_id: str,
    commit_sha: str | None,
    settings: Settings,
) -> dict[str, Any]:
    """Run commit analysis combining repository metadata, ML prediction, and changed files."""
    clean_repo = validate_repo_id(repository_id)
    paths = resolve_repository_paths(clean_repo, settings)
    repo_summary = get_indexed_repository(clean_repo, settings)
    prediction, target_commit = predict_commit_risk(
        repository_id=clean_repo,
        commit_sha=commit_sha,
        settings=settings,
        record_history=True,
    )

    headline = (
        target_commit.message.splitlines()[0][:140]
        if target_commit.message
        else ""
    )
    changed_files = [
        {
            "path": cf.path,
            "previous_path": cf.previous_path,
            "status": cf.status,
            "additions": int(cf.additions),
            "deletions": int(cf.deletions),
            "is_binary": bool(cf.is_binary),
            "scope_note": "Commit-level diff contributor (model does not output standalone per-file ML probabilities).",
        }
        for cf in target_commit.changed_files
    ]

    explanation_available = (
        paths.features_jsonl.exists()
        and (settings.artifacts_dir / "models" / "selected_model_pipeline.joblib").exists()
    )

    return {
        "repository": repo_summary,
        "analyzed_commit": {
            "commit_sha": target_commit.commit_sha,
            "short_sha": target_commit.commit_sha[:10],
            "author_name": target_commit.author_name,
            "timestamp_utc": target_commit.author_timestamp_iso,
            "message_headline": headline,
            "files_changed": len(target_commit.changed_files),
            "additions": sum(max(0, int(cf.additions)) for cf in target_commit.changed_files),
            "deletions": sum(max(0, int(cf.deletions)) for cf in target_commit.changed_files),
            "parent_count": len(target_commit.parent_shas),
        },
        "prediction": prediction,
        "changed_files": changed_files,
        "file_risk_model_supported": False,
        "file_risk_limitation": (
            "The trained ML pipeline predicts defect risk at the commit level; "
            "changed files reflect commit diff context rather than independent file-level probabilities."
        ),
        "explanation_available": explanation_available,
        "explanation_endpoint": f"{settings.api_v1_prefix}/explanations/{target_commit.commit_sha}?repo_id={clean_repo}",
    }


def list_analysis_history(
    *,
    settings: Settings,
    repository_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Return real persisted prediction/analysis history or empty list when none stored."""
    clean_repo = validate_repo_id(repository_id) if repository_id is not None else None
    store = AnalysisHistoryStore(settings.storage_dir / "analysis_history.jsonl")
    rows, total = store.list_records(repository_id=clean_repo, limit=limit, offset=offset)
    return {
        "repository_id": clean_repo,
        "total_count": total,
        "returned_count": len(rows),
        "offset": max(0, int(offset)),
        "records": rows,
        "persistence_note": (
            "Records reflect actual POST /predict or POST /analyze runs stored on the backend."
            if rows
            else "No real commit predictions have been persisted yet. Analyze a commit to record history."
        ),
    }
