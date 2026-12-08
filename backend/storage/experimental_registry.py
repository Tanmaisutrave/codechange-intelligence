"""Separate experimental model & evaluation registry (never modifies production artifacts)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import threading
from typing import Any

from fastapi import status

from app.core.exceptions import AppError

_EXP_REGISTRY_LOCK = threading.RLock()


class ExperimentalModelRegistry:
    """Stores experimental multi-repo & calibrated models separately from production."""

    def __init__(self, experiments_dir: Path) -> None:
        self.experiments_dir = experiments_dir
        self.registry_path = experiments_dir / "experimental_registry.json"

    def _read_unlocked(self) -> dict[str, Any]:
        if not self.registry_path.exists():
            return {
                "schema_version": "1.0",
                "production_default_model": "random_forest",
                "models": [],
            }
        try:
            doc = json.loads(self.registry_path.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                return doc
        except (OSError, ValueError):
            pass
        return {
            "schema_version": "1.0",
            "production_default_model": "random_forest",
            "models": [],
        }

    def save_entries(
        self,
        entries: list[dict[str, Any]],
        *,
        production_default_model: str = "random_forest",
        notes: list[str] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "schema_version": "1.0",
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "production_default_model": production_default_model,
            "auto_promote_experimental": False,
            "notes": notes
            or [
                "Original FastAPI random_forest model remains selected by default in production.",
                "Experimental LORO and post-hoc calibrated artifacts are stored strictly under artifacts/experiments/.",
            ],
            "models": entries,
        }
        with _EXP_REGISTRY_LOCK:
            self.experiments_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.registry_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(tmp, self.registry_path)
        return payload

    def load_registry(self, *, sanitize_paths: bool = False) -> dict[str, Any] | None:
        if not self.registry_path.exists():
            return None
        with _EXP_REGISTRY_LOCK:
            doc = self._read_unlocked()
        if not sanitize_paths:
            return doc
        sanitized = dict(doc)
        models_out: list[dict[str, Any]] = []
        for item in doc.get("models", []):
            copy_item = dict(item)
            raw_path = copy_item.pop("artifact_path", None)
            if isinstance(raw_path, str) and raw_path:
                copy_item["artifact_filename"] = Path(raw_path).name
            models_out.append(copy_item)
        sanitized["models"] = models_out
        return sanitized

    def get_model_entry(
        self,
        model_id: str,
        *,
        expected_schema: str | None = None,
        verify_checksum: bool = True,
    ) -> tuple[dict[str, Any], Path]:
        """Validate model registration, schema compatibility, path isolation, and SHA-256."""
        clean_id = (model_id or "").strip()
        if not clean_id:
            raise AppError(
                code="invalid_experimental_model_id",
                message="Experimental model identifier must not be empty.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not self.registry_path.exists():
            raise AppError(
                code="experimental_registry_unavailable",
                message="Experimental model registry is not initialized on this backend.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        with _EXP_REGISTRY_LOCK:
            doc = self._read_unlocked()

        match = next(
            (m for m in doc.get("models", []) if str(m.get("model_id")) == clean_id),
            None,
        )
        if match is None:
            raise AppError(
                code="experimental_model_not_found",
                message=f"Experimental model '{clean_id}' is not registered.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if bool(match.get("is_production_default", False)):
            raise AppError(
                code="invalid_experimental_model_state",
                message="Experimental registry entry cannot masquerade as production default.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        model_schema = str(match.get("feature_schema_version") or "")
        if expected_schema is not None and model_schema != expected_schema:
            raise AppError(
                code="incompatible_feature_schema",
                message=(
                    f"Model '{clean_id}' expects schema '{model_schema}', "
                    f"not '{expected_schema}'."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        raw_path = str(match.get("artifact_path") or "")
        if not raw_path:
            raise AppError(
                code="experimental_artifact_missing",
                message=f"Model '{clean_id}' lacks a registered artifact path.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        exp_root = self.experiments_dir.resolve()
        raw_p = Path(raw_path)
        candidate = (raw_p if raw_p.is_absolute() else (exp_root / raw_p)).resolve()
        if candidate != exp_root and not candidate.is_relative_to(exp_root):
            raise AppError(
                code="invalid_artifact_path",
                message="Experimental model artifact path resolves outside isolated experiments directory.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if not candidate.exists():
            raise AppError(
                code="experimental_artifact_missing",
                message=f"Artifact file for experimental model '{clean_id}' is missing on disk.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if verify_checksum:
            expected_sha = str(match.get("artifact_sha256") or "").strip().lower()
            actual_sha = hashlib.sha256(candidate.read_bytes()).hexdigest().lower()
            if not expected_sha or actual_sha != expected_sha:
                raise AppError(
                    code="artifact_checksum_mismatch",
                    message=f"Checksum verification failed for experimental model '{clean_id}'.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        return dict(match), candidate
