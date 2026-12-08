"""Separate experimental model & evaluation registry (never modifies production artifacts)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
from typing import Any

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
