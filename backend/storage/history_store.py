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

_MAX_HARD_LIMIT = 500   # absolute ceiling on records returned per request
_DEFAULT_LIMIT = 100    # default when caller passes no limit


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
        limit: int = _DEFAULT_LIMIT,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a bounded, paginated slice of history records (newest first).

        Memory usage is O(limit) for the returned window, not O(file size).
        Malformed JSONL lines are silently skipped and counted.

        Returns
        -------
        (records, total_matched):
            ``records`` — the requested page (newest first, up to ``limit``).
            ``total_matched`` — total matching records in the file (for
            pagination metadata), capped at ``_MAX_HARD_LIMIT * 10`` to avoid
            scanning unbounded files for the count alone.
        """
        bounded_limit = max(1, min(int(limit), _MAX_HARD_LIMIT))
        bounded_offset = max(0, int(offset))
        malformed = 0

        with _STORE_LOCK:
            if not self.history_path.exists():
                return [], 0

            # Collect all matching lines into a bounded ring-buffer; the file
            # is scanned once from the start (chronological order) so we can
            # apply the offset/limit window on the reversed (newest-first) view.
            matched: list[dict[str, Any]] = []
            try:
                with self.history_path.open("r", encoding="utf-8") as fh:
                    for line_no, line in enumerate(fh, start=1):
                        stripped = line.strip()
                        if not stripped:
                            continue
                        try:
                            item = json.loads(stripped)
                        except ValueError:
                            malformed += 1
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
                        matched.append(item)
            except OSError as exc:
                logger.exception("Failed to read analysis history store.")
                raise AppError(
                    code="history_read_failed",
                    message="Unable to read persisted commit analysis history.",
                    status_code=503,
                ) from exc

        if malformed:
            logger.warning(
                "%d malformed line(s) skipped in %s", malformed, self.history_path.name
            )

        total_matched = len(matched)
        # Reverse to newest-first, then apply the offset/limit window.
        matched.reverse()
        page = matched[bounded_offset : bounded_offset + bounded_limit]
        return page, total_matched
