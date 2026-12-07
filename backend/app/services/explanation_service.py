"""Cached service for serving local SHAP commit explanations over FastAPI."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

from fastapi import status
import joblib

from app.core.config import Settings
from app.core.exceptions import AppError
from ml.explainability.pipeline import format_local_commit_explanation
from ml.explainability.shap_explainer import (
    ModelShapExplainer,
    extract_training_background,
)
from ml.preprocessing.dataset_prep import load_jsonl

_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")


class CachedLocalExplainerState:
    """Holds preloaded model, SHAP explainer, threshold, and indexed commit features."""

    def __init__(
        self,
        *,
        models_dir: Path,
        features_jsonl: Path,
        background_size: int = 100,
    ) -> None:
        meta_path = models_dir / "model_metadata.json"
        cols_path = models_dir / "feature_columns.json"
        model_path = models_dir / "selected_model_pipeline.joblib"
        cfg_path = models_dir / "training_config.json"

        for req_path in (meta_path, cols_path, model_path, features_jsonl):
            if not req_path.exists():
                raise AppError(
                    code="explainability_artifacts_unavailable",
                    message="Trained model or feature artifacts are unavailable for explanation.",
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

        records = load_jsonl(features_jsonl)
        self.records_by_sha: dict[str, dict[str, Any]] = {
            str(r["commit_sha"]).lower(): r for r in records if "commit_sha" in r
        }

        split_cfg = train_cfg.get("split_strategy", {})
        X_bg_raw, _y_bg, _bg_info = extract_training_background(
            feature_records=records,
            feature_columns=self.feature_columns,
            train_ratio=float(split_cfg.get("train_ratio", 0.70)),
            val_ratio=float(split_cfg.get("val_ratio", 0.15)),
            background_size=background_size,
            random_state=int(train_cfg.get("random_state", 42)),
        )
        self.explainer = ModelShapExplainer(
            model_name=self.model_name,
            pipeline=self.pipeline,
            base_feature_columns=self.feature_columns,
            background_raw=X_bg_raw,
        )

    def explain_commit(self, commit_sha: str) -> dict[str, Any]:
        norm_sha = commit_sha.strip().lower()
        if not _SHA40_RE.match(norm_sha):
            raise AppError(
                code="invalid_commit_sha",
                message="Commit SHA must be a valid 40-character hexadecimal string.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        rec = self.records_by_sha.get(norm_sha)
        if rec is None:
            raise AppError(
                code="commit_not_found",
                message=f"Commit '{norm_sha}' was not found in the indexed feature dataset.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        shap_res = self.explainer.explain_single_dict(rec.get("features") or {})
        return format_local_commit_explanation(
            commit_record=rec,
            shap_result=shap_res,
            row_index=0,
            explainer=self.explainer,
            selected_threshold=self.selected_threshold,
            include_transformed=False,
        )


@lru_cache(maxsize=4)
def _load_cached_state(
    models_dir_str: str, features_jsonl_str: str
) -> CachedLocalExplainerState:
    return CachedLocalExplainerState(
        models_dir=Path(models_dir_str),
        features_jsonl=Path(features_jsonl_str),
    )


def get_commit_explanation(
    commit_sha: str,
    *,
    settings: Settings,
    repo_id: str = "fastapi",
) -> dict[str, Any]:
    """Validate commit SHA and return cached local SHAP explanation."""
    if not _SHA40_RE.match((commit_sha or "").strip()):
        raise AppError(
            code="invalid_commit_sha",
            message="Commit SHA must be a valid 40-character hexadecimal string.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    models_dir = settings.artifacts_dir / "models"
    features_jsonl = (
        settings.processed_data_dir / repo_id / "features" / "commit_features.jsonl"
    )
    state = _load_cached_state(str(models_dir), str(features_jsonl))
    return state.explain_commit(commit_sha)
