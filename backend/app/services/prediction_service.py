"""Prediction, commit analysis, and persistence service for Phase 8.8."""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import threading
from typing import Any, Literal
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
    list_indexed_repositories,
    resolve_repository_paths,
)
from ml.explainability.feature_mapping import raw_dict_to_matrix
from ml.features.inference_builder import (
    build_inference_features_for_commit,
    extract_single_commit_record,
)
from ml.preprocessing.dataset_prep import load_jsonl
from storage.history_store import AnalysisHistoryStore, normalize_utc_timestamp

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


def _resolve_repository_display_name(
    paths: ResolvedRepositoryPaths,
    settings: Settings,
    explicit_name: str | None = None,
) -> str | None:
    if explicit_name and explicit_name.strip():
        return explicit_name.strip()
    if paths.registry_entry and paths.registry_entry.get("full_name"):
        return str(paths.registry_entry["full_name"])
    try:
        summary = get_indexed_repository(paths.repository_id, settings)
        full_name = summary.get("full_name")
        return str(full_name) if full_name else None
    except AppError:
        return None


def predict_commit_risk(
    *,
    repository_id: str,
    commit_sha: str | None,
    settings: Settings,
    record_history: bool = True,
    analysis_source: Literal["predict", "analyze"] = "predict",
    idempotency_key: str | None = None,
    repository_name: str | None = None,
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
    raw_prob = float(probs[0])
    if not math.isfinite(raw_prob):
        raise AppError(
            code="invalid_prediction_output",
            message="Model inference produced a non-finite probability score.",
            status_code=500,
        )
    prob = float(np.clip(raw_prob, 0.0, 1.0))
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
    resolved_repo_name = _resolve_repository_display_name(
        paths, settings, explicit_name=repository_name
    )
    clean_idem = (
        idempotency_key.strip()[:64]
        if isinstance(idempotency_key, str) and idempotency_key.strip()
        else None
    )
    analysis_id = f"anl-{uuid.uuid4().hex[:16]}" if record_history else None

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
        "analysis_id": analysis_id,
    }

    if record_history and analysis_id is not None:
        headline = (
            target_commit.message.splitlines()[0][:140]
            if target_commit.message
            else ""
        )
        normalized_commit_ts = (
            normalize_utc_timestamp(target_commit.author_timestamp_iso)
            or target_commit.author_timestamp_iso
        )
        explanation_avail = bool(
            paths.commits_jsonl.exists()
            and (settings.artifacts_dir / "models" / "selected_model_pipeline.joblib").exists()
        )
        store = AnalysisHistoryStore(settings.storage_dir / "analysis_history.jsonl")
        wrote = store.append_record(
            {
                "analysis_id": analysis_id,
                "repository_id": repo_id,
                "repository_name": resolved_repo_name,
                "commit_sha": target_commit.commit_sha.lower(),
                "short_sha": target_commit.commit_sha[:10].lower(),
                "commit_timestamp_utc": normalized_commit_ts,
                "author_name": target_commit.author_name or "Unknown",
                "message_headline": headline,
                "risk_probability": round(prob, 8),
                "risk_category": risk_category,
                "predicted_class": predicted_class,
                "threshold_used": bundle.selected_threshold,
                "model_name": bundle.model_name,
                "model_version": bundle.model_version,
                "probability_calibrated": bundle.probability_calibrated,
                "explanation_available": explanation_avail,
                "analyzed_at_utc": now_dt.isoformat(),
                "analysis_source": analysis_source,
                "prediction_status": "succeeded",
                "idempotency_key": clean_idem,
                "is_external_repository": is_external,
                "model_domain_status": domain_status,
            }
        )
        if not wrote and clean_idem is not None:
            existing_rows, _ = store.list_records(repository_id=repo_id, limit=50)
            matched = next(
                (r for r in existing_rows if r.get("idempotency_key") == clean_idem),
                None,
            )
            if matched and matched.get("analysis_id"):
                prediction["analysis_id"] = str(matched["analysis_id"])

    return prediction, target_commit


def analyze_repository_commit(
    *,
    repository_id: str,
    commit_sha: str | None,
    settings: Settings,
    idempotency_key: str | None = None,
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
        analysis_source="analyze",
        idempotency_key=idempotency_key,
        repository_name=str(repo_summary.get("full_name") or "") or None,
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
    search: str | None = None,
    risk_tier: str | None = None,
    model_name: str | None = None,
    analysis_source: str | None = None,
    prediction_status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    sort_by: str = "analyzed_at_utc",
    sort_order: str = "desc",
    page: int | None = None,
    page_size: int | None = None,
    limit: int | None = None,
    offset: int | None = None,
) -> dict[str, Any]:
    """Search, filter, sort, paginate, and summarize persisted prediction/analysis history."""
    clean_repo = validate_repo_id(repository_id) if repository_id is not None else None
    history_path = settings.storage_dir / "analysis_history.jsonl"

    repo_names: dict[str, str] = {}
    if history_path.exists():
        try:
            for repo_item in list_indexed_repositories(settings):
                rid = str(repo_item.get("repository_id") or "")
                fname = str(repo_item.get("full_name") or "")
                if rid and fname:
                    repo_names[rid] = fname
        except Exception as exc:
            logger.warning("Unable to load indexed repository display names: %s", exc)
            repo_names = {}

    store = AnalysisHistoryStore(history_path)
    query_res = store.query_records(
        repository_id=clean_repo,
        search=search,
        risk_tier=risk_tier,
        model_name=model_name,
        analysis_source=analysis_source,
        prediction_status=prediction_status,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        limit=limit,
        offset=offset,
        repo_name_map=repo_names,
    )

    normalized_rows: list[dict[str, Any]] = []
    for row in query_res["records"]:
        item = dict(row)
        rid = str(item.get("repository_id") or "")
        if not item.get("repository_name") and rid in repo_names:
            item["repository_name"] = repo_names[rid]
        if item.get("analysis_source") not in {"predict", "analyze", "unknown"}:
            item["analysis_source"] = "unknown"
        if item.get("prediction_status") != "succeeded":
            item["prediction_status"] = "succeeded"
        if isinstance(item.get("analyzed_at_utc"), str):
            norm_at = normalize_utc_timestamp(item["analyzed_at_utc"])
            if norm_at:
                item["analyzed_at_utc"] = norm_at
        if isinstance(item.get("commit_timestamp_utc"), str) and item["commit_timestamp_utc"]:
            norm_ct = normalize_utc_timestamp(item["commit_timestamp_utc"])
            if norm_ct:
                item["commit_timestamp_utc"] = norm_ct
        normalized_rows.append(item)

    if normalized_rows:
        note = "Records reflect actual POST /predict or POST /analyze runs stored on the backend."
    elif query_res["summary"]["scope"] == "filtered":
        note = "No persisted commit analyses match the active search or filter criteria."
    else:
        note = "No real commit predictions have been persisted yet. Analyze a commit to record history."

    return {
        "repository_id": clean_repo,
        "total_count": query_res["total_count"],
        "returned_count": len(normalized_rows),
        "limit": query_res["limit"],
        "offset": query_res["offset"],
        "page": query_res["page"],
        "page_size": query_res["page_size"],
        "total_pages": query_res["total_pages"],
        "has_more": query_res["has_more"],
        "has_next_page": query_res["has_next_page"],
        "has_previous_page": query_res["has_previous_page"],
        "records": normalized_rows,
        "applied_filters": query_res["applied_filters"],
        "summary": query_res["summary"],
        "persistence_note": note,
    }
