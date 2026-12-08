"""Thread-safe JSONL store for real prediction and analysis history."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import threading
from typing import Any

from app.core.exceptions import AppError

logger = logging.getLogger("codechange.storage")
_STORE_LOCK = threading.RLock()


def is_storage_writable(storage_dir: Path) -> bool:
    """Verify storage directory exists or can be created and is writable."""
    probe_path = storage_dir / ".healthcheck_write_probe"
    try:
        with _STORE_LOCK:
            storage_dir.mkdir(parents=True, exist_ok=True)
            probe_path.write_text("ok", encoding="utf-8")
            probe_path.unlink(missing_ok=True)
        return True
    except OSError as exc:
        logger.warning("Storage writability check failed: %s", exc)
        return False


class AnalysisHistoryStore:
    """Persists and reads real prediction/analysis records without demo fabrication."""

    def __init__(self, history_path: Path) -> None:
        self.history_path = history_path

    def append_record(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False) + "\n"
        try:
            with _STORE_LOCK:
                self.history_path.parent.mkdir(parents=True, exist_ok=True)
                with self.history_path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(line)
                    fh.flush()
        except OSError as exc:
            logger.exception("Failed to append prediction history record.")
            raise AppError(
                code="history_persistence_failed",
                message="Unable to persist commit analysis record to backend storage.",
                status_code=503,
            ) from exc

    def list_records(
        self,
        *,
        repository_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 500))
        with _STORE_LOCK:
            if not self.history_path.exists():
                return []
            rows: list[dict[str, Any]] = []
            try:
                with self.history_path.open("r", encoding="utf-8") as fh:
                    for line_no, line in enumerate(fh, start=1):
                        stripped = line.strip()
                        if not stripped:
                            continue
                        try:
                            item = json.loads(stripped)
                        except ValueError:
                            logger.warning(
                                "Skipping malformed JSONL line %d in %s",
                                line_no,
                                self.history_path.name,
                            )
                            continue
                        if not isinstance(item, dict):
                            continue
                        if repository_id and item.get("repository_id") != repository_id:
                            continue
                        rows.append(item)
            except OSError as exc:
                logger.exception("Failed to read analysis history store.")
                raise AppError(
                    code="history_read_failed",
                    message="Unable to read persisted commit analysis history.",
                    status_code=503,
                ) from exc
        rows.reverse()
        return rows[:bounded_limit]
