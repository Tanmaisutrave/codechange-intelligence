"""Thread-safe JSONL store for real prediction and analysis history."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import math
from pathlib import Path
import threading
from typing import Any

from fastapi import status

from app.core.exceptions import AppError

logger = logging.getLogger("codechange.storage")
_STORE_LOCK = threading.RLock()

_MAX_HARD_LIMIT = 500   # absolute ceiling on records returned per request
_DEFAULT_LIMIT = 100    # default when caller passes no limit
_VALID_CATEGORIES = frozenset({"Low", "Medium", "High", "Critical", "low", "medium", "high", "critical"})


def normalize_utc_timestamp(raw_ts: str | None) -> str | None:
    """Parse an ISO-8601 timestamp string and normalize it to UTC ISO-8601."""
    if not raw_ts or not isinstance(raw_ts, str):
        return None
    cleaned = raw_ts.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def _is_valid_probability(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    num = float(value)
    return math.isfinite(num) and 0.0 <= num <= 1.0


def _validate_record_integrity(item: dict[str, Any]) -> bool:
    """Validate structural integrity and safety invariants of a persisted history item."""
    repo_id = item.get("repository_id")
    if not isinstance(repo_id, str) or not repo_id.strip():
        return False

    has_commit = "commit_sha" in item and item["commit_sha"] is not None
    has_analysis_id = "analysis_id" in item and item["analysis_id"] is not None
    if not has_commit and not has_analysis_id:
        return False

    if "commit_sha" in item:
        commit_sha = item["commit_sha"]
        if not isinstance(commit_sha, str) or not commit_sha.strip():
            return False

    if "analysis_id" in item and item["analysis_id"] is not None:
        if not isinstance(item["analysis_id"], str) or not item["analysis_id"].strip():
            return False

    pred_status = item.get("prediction_status")
    if pred_status is not None and pred_status != "succeeded":
        return False

    if "risk_probability" in item and item["risk_probability"] is not None:
        if not _is_valid_probability(item["risk_probability"]):
            return False

    if "predicted_class" in item and item["predicted_class"] is not None:
        pc = item["predicted_class"]
        if isinstance(pc, bool) or pc not in (0, 1):
            return False

    if "risk_category" in item and item["risk_category"] is not None:
        rc = item["risk_category"]
        if not isinstance(rc, str) or rc not in _VALID_CATEGORIES:
            return False

    return True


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

    def _find_existing_duplicate(
        self,
        *,
        analysis_id: str | None,
        idempotency_key: str | None,
        repository_id: str,
        commit_sha: str | None,
    ) -> dict[str, Any] | None:
        if not self.history_path.exists():
            return None
        if not analysis_id and not idempotency_key:
            return None

        try:
            with self.history_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        existing = json.loads(stripped)
                    except ValueError:
                        continue
                    if not isinstance(existing, dict):
                        continue
                    if analysis_id and existing.get("analysis_id") == analysis_id:
                        return existing
                    if (
                        idempotency_key
                        and existing.get("idempotency_key") == idempotency_key
                        and existing.get("repository_id") == repository_id
                        and existing.get("commit_sha") == commit_sha
                    ):
                        return existing
        except OSError:
            return None
        return None

    def append_record(self, record: dict[str, Any]) -> bool:
        """Validate and append one analysis event record.

        Returns ``True`` when written, or ``False`` if skipped due to an identical
        ``idempotency_key`` or duplicate ``analysis_id``.
        """
        if not isinstance(record, dict) or not _validate_record_integrity(record):
            raise AppError(
                code="invalid_history_record",
                message="Refused to persist invalid or failed analysis history record.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        payload = dict(record)
        if isinstance(payload.get("analyzed_at_utc"), str):
            norm_analyzed = normalize_utc_timestamp(payload["analyzed_at_utc"])
            if norm_analyzed is None:
                raise AppError(
                    code="invalid_history_record",
                    message="Invalid analyzed_at_utc timestamp on history record.",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            payload["analyzed_at_utc"] = norm_analyzed

        if isinstance(payload.get("commit_timestamp_utc"), str) and payload["commit_timestamp_utc"]:
            norm_commit_ts = normalize_utc_timestamp(payload["commit_timestamp_utc"])
            if norm_commit_ts is not None:
                payload["commit_timestamp_utc"] = norm_commit_ts

        analysis_id = payload.get("analysis_id")
        idempotency_key = payload.get("idempotency_key")
        repo_id = str(payload["repository_id"])
        raw_commit_sha = payload.get("commit_sha")
        commit_sha = str(raw_commit_sha) if raw_commit_sha is not None else None

        try:
            with _STORE_LOCK:
                dup = self._find_existing_duplicate(
                    analysis_id=str(analysis_id) if analysis_id else None,
                    idempotency_key=str(idempotency_key) if idempotency_key else None,
                    repository_id=repo_id,
                    commit_sha=commit_sha,
                )
                if dup is not None:
                    logger.info(
                        "Skipped duplicate history write for repo=%s sha=%s (analysis_id=%s, idempotency_key=%s)",
                        repo_id,
                        (commit_sha or "")[:10],
                        analysis_id,
                        idempotency_key,
                    )
                    return False

                line = json.dumps(payload, ensure_ascii=False) + "\n"
                self.history_path.parent.mkdir(parents=True, exist_ok=True)
                with self.history_path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(line)
                    fh.flush()
                return True
        except AppError:
            raise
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
        """Return a bounded, paginated slice of valid history records (newest first)."""
        bounded_limit = max(1, min(int(limit), _MAX_HARD_LIMIT))
        bounded_offset = max(0, int(offset))
        malformed = 0
        invalid_records = 0

        with _STORE_LOCK:
            if not self.history_path.exists():
                return [], 0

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
                        if not _validate_record_integrity(item):
                            invalid_records += 1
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

        if malformed or invalid_records:
            logger.warning(
                "Skipped %d malformed and %d invalid record(s) in %s",
                malformed,
                invalid_records,
                self.history_path.name,
            )

        total_matched = len(matched)
        matched.reverse()
        page = matched[bounded_offset : bounded_offset + bounded_limit]
        return page, total_matched
