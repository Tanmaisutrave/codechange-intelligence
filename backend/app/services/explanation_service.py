"""Cached service for serving local SHAP commit explanations across multiple repositories."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import threading
from typing import Any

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
    build_domain_warning,
    resolve_repository_paths,
)
from ml.explainability.pipeline import format_local_commit_explanation
from ml.explainability.shap_explainer import (
    ModelShapExplainer,
    extract_training_background,
)
from ml.preprocessing.dataset_prep import load_jsonl

_EXPLAINER_LOCK = threading.RLock()


class CachedModelShapEngine:
    """Holds preloaded trained model pipeline and SHAP explainer independent of target repo."""

    def __init__(
        self,
        *,
        models_dir: Path,
        background_features_jsonl: Path | None,
        background_size: int = 100,
    ) -> None:
        meta_path = models_dir / "model_metadata.json"
        cols_path = models_dir / "feature_columns.json"
        model_path = models_dir / "selected_model_pipeline.joblib"
        cfg_path = models_dir / "training_config.json"

        for req_path in (meta_path, cols_path, model_path):
            if not req_path.exists():
                raise AppError(
                    code="explainability_artifacts_unavailable",
                    message="Trained model artifacts are unavailable for explanation.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        model_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        cols_doc = json.loads(cols_path.read_text(encoding="utf-8"))
        train_cfg = (
            json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        )

        self.model_name = str(model_meta["selected_model_name"])
        self.selected_threshold = float(model_meta["selected_threshold"])
        self.feature_columns = list(cols_doc["feature_columns"])
        self.pipeline = joblib.load(model_path)

        X_bg_raw: np.ndarray | None = None
        if background_features_jsonl is not None and background_features_jsonl.exists():
            bg_records = load_jsonl(background_features_jsonl)
            split_cfg = train_cfg.get("split_strategy", {})
            try:
                X_bg_raw, _y_bg, _bg_info = extract_training_background(
                    feature_records=bg_records,
                    feature_columns=self.feature_columns,
                    train_ratio=float(split_cfg.get("train_ratio", 0.70)),
                    val_ratio=float(split_cfg.get("val_ratio", 0.15)),
                    background_size=background_size,
                    random_state=int(train_cfg.get("random_state", 42)),
                )
            except (ValueError, KeyError):
                X_bg_raw = None

        if X_bg_raw is None:
            # TreeExplainer(RandomForestClassifier) uses tree_path_dependent mode; a clean
            # single baseline vector avoids requiring SZZ labels from external repositories.
            X_bg_raw = np.zeros((1, len(self.feature_columns)), dtype=np.float64)

        self.explainer = ModelShapExplainer(
            model_name=self.model_name,
            pipeline=self.pipeline,
            base_feature_columns=self.feature_columns,
            background_raw=X_bg_raw,
        )

    def explain_record(
        self,
        rec: dict[str, Any],
        *,
        is_external_repository: bool,
        domain_warning: str | None,
    ) -> dict[str, Any]:
        shap_res = self.explainer.explain_single_dict(rec.get("features") or {})
        payload = format_local_commit_explanation(
            commit_record=rec,
            shap_result=shap_res,
            row_index=0,
            explainer=self.explainer,
            selected_threshold=self.selected_threshold,
            include_transformed=False,
        )
        payload["is_external_repository"] = is_external_repository
        payload["model_domain_status"] = (
            "experimental_cross_repository"
            if is_external_repository
            else "in_domain_baseline"
        )
        payload["domain_warning"] = domain_warning
        return payload


@lru_cache(maxsize=4)
def _load_cached_engine(
    models_dir_str: str, background_jsonl_str: str
) -> CachedModelShapEngine:
    bg_path = Path(background_jsonl_str) if background_jsonl_str else None
    return CachedModelShapEngine(
        models_dir=Path(models_dir_str),
        background_features_jsonl=bg_path,
    )


@lru_cache(maxsize=16)
def _load_repo_feature_records_map(
    features_jsonl_str: str,
) -> dict[str, dict[str, Any]]:
    path = Path(features_jsonl_str)
    if not path.exists():
        return {}
    rows = load_jsonl(path)
    return {str(r["commit_sha"]).lower(): r for r in rows if "commit_sha" in r}


def clear_explanation_caches() -> None:
    """Reset cached SHAP engine and repository feature records maps."""
    with _EXPLAINER_LOCK:
        _load_cached_engine.cache_clear()
        _load_repo_feature_records_map.cache_clear()


# Alias preserved for existing tests calling `_load_cached_state.cache_clear()`
_load_cached_state = _load_cached_engine


def get_commit_explanation(
    commit_sha: str,
    *,
    settings: Settings,
    repo_id: str = "fastapi",
) -> dict[str, Any]:
    """Validate commit SHA + repo_id and return cached local SHAP explanation."""
    clean_sha = validate_commit_sha(commit_sha, require_full_40=True)
    clean_repo = validate_repo_id(repo_id)

    models_dir = settings.artifacts_dir / "models"
    meta_path = models_dir / "model_metadata.json"
    cols_path = models_dir / "feature_columns.json"
    model_path = models_dir / "selected_model_pipeline.joblib"
    for req_path in (meta_path, cols_path, model_path):
        if not req_path.exists():
            raise AppError(
                code="explainability_artifacts_unavailable",
                message="Trained model artifacts are unavailable for explanation.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    paths = None
    try:
        paths = resolve_repository_paths(clean_repo, settings)
    except AppError as exc:
        if exc.code != "repository_not_found":
            raise

    if paths is not None:
        if not paths.is_baseline_corpus and paths.indexing_status != "ready":
            raise AppError(
                code="repository_not_ready",
                message=(
                    f"Repository '{clean_repo}' indexing status is '{paths.indexing_status}'; "
                    "SHAP explanations are available once indexing completes."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )
        features_jsonl = paths.features_jsonl
        is_external = not paths.is_baseline_corpus
        domain_warning = build_domain_warning(
            is_baseline_corpus=paths.is_baseline_corpus,
            feature_availability=(paths.registry_entry or {}).get("feature_availability"),
        )
    else:
        features_jsonl = resolve_safe_subpath(
            settings.processed_data_dir, clean_repo, "features", "commit_features.jsonl"
        )
        is_external = False
        domain_warning = None

    if not features_jsonl.exists():
        raise AppError(
            code="explainability_artifacts_unavailable",
            message=f"Feature dataset for repository '{clean_repo}' is unavailable for SHAP explanation.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    trained_repo = "fastapi"
    try:
        meta_doc = json.loads(meta_path.read_text(encoding="utf-8"))
        trained_repo = str(meta_doc.get("repository_id") or "fastapi")
    except (OSError, ValueError):
        trained_repo = "fastapi"

    baseline_bg = (
        settings.processed_data_dir / trained_repo / "features" / "commit_features.jsonl"
    )
    bg_arg = str(baseline_bg) if baseline_bg.exists() else ""

    with _EXPLAINER_LOCK:
        engine = _load_cached_engine(str(models_dir), bg_arg)
        records_map = _load_repo_feature_records_map(str(features_jsonl))

    rec = records_map.get(clean_sha)
    if rec is None:
        raise AppError(
            code="commit_not_found",
            message=f"Commit '{clean_sha}' was not found in repository '{clean_repo}' feature index.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return engine.explain_record(
        rec,
        is_external_repository=is_external,
        domain_warning=domain_warning,
    )
