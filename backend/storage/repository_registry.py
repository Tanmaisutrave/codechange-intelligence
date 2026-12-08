"""Thread-safe atomic JSON registry for onboarded external Git repositories."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import threading
from typing import Any

logger = logging.getLogger("codechange.registry")

REGISTRY_LOCK = threading.RLock()
ACTIVE_JOBS: set[str] = set()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class RepositoryRegistry:
    """Persists multi-repository metadata and indexing state safely on single-node storage."""

    def __init__(self, repositories_dir: Path) -> None:
        self.repositories_dir = repositories_dir
        self.registry_path = repositories_dir / "registry.json"

    def _read_raw_unlocked(self) -> dict[str, dict[str, Any]]:
        if not self.registry_path.exists():
            return {}
        try:
            payload = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("Failed to parse repository registry JSON: %s", exc)
            return {}
        if not isinstance(payload, dict):
            return {}
        repos = payload.get("repositories")
        if not isinstance(repos, dict):
            return {}
        return {str(k): dict(v) for k, v in repos.items() if isinstance(v, dict)}

    def _write_raw_unlocked(self, repos: dict[str, dict[str, Any]]) -> None:
        self.repositories_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.registry_path.with_suffix(".json.tmp")
        doc = {
            "schema_version": "1.0",
            "updated_at_utc": _now_iso(),
            "repositories": repos,
        }
        tmp_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        os.replace(tmp_path, self.registry_path)

    def _reconcile_interrupted_unlocked(
        self, repos: dict[str, dict[str, Any]]
    ) -> bool:
        changed = False
        for repo_id, entry in repos.items():
            status_val = entry.get("indexing_status")
            if status_val in {"pending", "cloning", "indexing"} and repo_id not in ACTIVE_JOBS:
                entry["indexing_status"] = "failed"
                entry["progress_stage"] = "interrupted"
                entry["error_message"] = (
                    "Repository indexing was interrupted by a server restart; trigger re-index to retry."
                )
                entry["updated_at_utc"] = _now_iso()
                changed = True
        return changed

    def list_entries(self) -> list[dict[str, Any]]:
        with REGISTRY_LOCK:
            repos = self._read_raw_unlocked()
            if self._reconcile_interrupted_unlocked(repos):
                self._write_raw_unlocked(repos)
            return sorted(
                repos.values(),
                key=lambda item: (str(item.get("created_at_utc") or ""), str(item.get("repository_id") or "")),
            )

    def get_entry(self, repo_id: str) -> dict[str, Any] | None:
        with REGISTRY_LOCK:
            repos = self._read_raw_unlocked()
            if self._reconcile_interrupted_unlocked(repos):
                self._write_raw_unlocked(repos)
            entry = repos.get(repo_id)
            return dict(entry) if entry is not None else None

    def upsert_entry(self, repo_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        with REGISTRY_LOCK:
            repos = self._read_raw_unlocked()
            existing = dict(repos.get(repo_id, {}))
            now = _now_iso()
            existing.setdefault("created_at_utc", now)
            existing.update(fields)
            existing["repository_id"] = repo_id
            existing["updated_at_utc"] = now
            repos[repo_id] = existing
            self._write_raw_unlocked(repos)
            return dict(existing)

    def find_duplicate(
        self, *, repo_id: str, full_name: str, canonical_url: str
    ) -> dict[str, Any] | None:
        norm_name = full_name.strip().lower()
        norm_url = canonical_url.strip().lower()
        with REGISTRY_LOCK:
            repos = self._read_raw_unlocked()
            if repo_id in repos:
                return dict(repos[repo_id])
            for entry in repos.values():
                if str(entry.get("full_name") or "").strip().lower() == norm_name:
                    return dict(entry)
                if str(entry.get("repository_url") or "").strip().lower() == norm_url:
                    return dict(entry)
        return None
