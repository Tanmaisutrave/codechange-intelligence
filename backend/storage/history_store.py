"""Thread-safe JSONL + indexed SQLite store for real prediction and analysis history."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import logging
import math
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any

from fastapi import status

from app.core.exceptions import AppError

logger = logging.getLogger("codechange.storage")
_STORE_LOCK = threading.RLock()

_MAX_HARD_LIMIT = 500   # absolute ceiling on records returned per request
_DEFAULT_LIMIT = 100    # default page size when caller omits pagination limits
_SYNC_BATCH_SIZE = 500  # bounded streaming batch size during JSONL -> SQLite sync

_VALID_CATEGORIES = frozenset(
    {"Low", "Medium", "High", "Critical", "low", "medium", "high", "critical"}
)
_CANONICAL_TIER_MAP = {
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "critical": "Critical",
}
_RISK_TIER_RANK = {
    "Critical": 4,
    "High": 3,
    "Medium": 2,
    "Low": 1,
}
_VALID_RISK_FILTERS = frozenset({"HIGH", "MEDIUM", "LOW", "CRITICAL"})
_VALID_ANALYSIS_SOURCES = frozenset({"predict", "analyze", "unknown"})
_VALID_PREDICTION_STATUSES = frozenset({"succeeded", "failed"})
_VALID_SORT_FIELDS = frozenset(
    {"analyzed_at_utc", "risk_probability", "risk_tier", "repository_name"}
)
_VALID_SORT_ORDERS = frozenset({"asc", "desc"})
_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def normalize_utc_timestamp(raw_ts: str | None) -> str | None:
    """Parse an ISO-8601 timestamp string and normalize it to UTC ISO-8601."""
    if not raw_ts or not isinstance(raw_ts, str):
        return None
    cleaned = raw_ts.strip()
    if not cleaned:
        return None
    if cleaned.endswith(("Z", "z")):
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


def _parse_utc_epoch(normalized_iso: str | None) -> float | None:
    if not normalized_iso:
        return None
    try:
        return datetime.fromisoformat(normalized_iso).timestamp()
    except ValueError:
        return None


def parse_date_boundary(
    raw_value: str | None, *, end_of_day: bool = False
) -> tuple[str | None, float | None]:
    """Parse and validate a date/timestamp query boundary into normalized UTC ISO & epoch."""
    if raw_value is None:
        return None, None
    cleaned = raw_value.strip()
    if not cleaned:
        return None, None
    if _CONTROL_CHARS_RE.search(cleaned):
        raise AppError(
            code="invalid_date_range",
            message="Date filter contains unsupported control characters.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if _DATE_ONLY_RE.fullmatch(cleaned):
        try:
            base = datetime.strptime(cleaned, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise AppError(
                code="invalid_date_range",
                message=f"Invalid calendar date '{cleaned}'. Use YYYY-MM-DD or ISO-8601 format.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        if end_of_day:
            base = base.replace(hour=23, minute=59, second=59, microsecond=999999)
        return base.isoformat(), base.timestamp()

    normalized = normalize_utc_timestamp(cleaned)
    if normalized is None:
        raise AppError(
            code="invalid_date_range",
            message=f"Invalid timestamp '{cleaned}'. Use YYYY-MM-DD or ISO-8601 format.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return normalized, _parse_utc_epoch(normalized)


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


def _validate_clean_text_param(value: str | None, *, code: str, field_name: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if _CONTROL_CHARS_RE.search(cleaned):
        raise AppError(
            code=code,
            message=f"Parameter '{field_name}' contains unsupported control characters.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return cleaned


def _escape_like_pattern(term: str) -> str:
    return (
        term.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _file_head_hash(path: Path) -> str:
    with path.open("rb") as fh:
        head = fh.read(4096)
    return hashlib.sha256(head).hexdigest()


def _hash_repo_map(repo_name_map: dict[str, str] | None) -> str:
    if not repo_name_map:
        return ""
    encoded = json.dumps(sorted(repo_name_map.items()), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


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


def _empty_summary(scope: str = "all") -> dict[str, Any]:
    return {
        "total_records": 0,
        "high_risk_count": 0,
        "critical_risk_count": 0,
        "medium_risk_count": 0,
        "low_risk_count": 0,
        "distinct_repositories": 0,
        "distinct_commits": 0,
        "scope": scope,
    }


class AnalysisHistoryStore:
    """Persists real prediction history in JSONL with an indexed SQLite query engine."""

    def __init__(self, history_path: Path) -> None:
        self.history_path = history_path
        self.db_path = history_path.with_suffix(".sqlite3")

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA temp_store=MEMORY")
        return conn

    def _init_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS analysis_history (
                seq_no INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_id TEXT,
                repository_id TEXT NOT NULL,
                repository_name TEXT,
                commit_sha TEXT,
                short_sha TEXT,
                message_headline TEXT,
                author_name TEXT,
                analyzed_at_utc TEXT,
                analyzed_at_epoch REAL,
                commit_timestamp_utc TEXT,
                risk_probability REAL,
                risk_category TEXT,
                risk_tier_rank INTEGER,
                predicted_class INTEGER,
                model_name TEXT,
                model_version TEXT,
                analysis_source TEXT NOT NULL DEFAULT 'unknown',
                prediction_status TEXT NOT NULL DEFAULT 'succeeded',
                idempotency_key TEXT,
                record_json TEXT NOT NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_history_analysis_id_unique
                ON analysis_history(analysis_id)
                WHERE analysis_id IS NOT NULL;
            CREATE INDEX IF NOT EXISTS idx_history_repo_analyzed
                ON analysis_history(repository_id, analyzed_at_epoch DESC, seq_no DESC);
            CREATE INDEX IF NOT EXISTS idx_history_analyzed_seq
                ON analysis_history(analyzed_at_epoch DESC, seq_no DESC);
            CREATE INDEX IF NOT EXISTS idx_history_risk_category
                ON analysis_history(risk_category);
            CREATE INDEX IF NOT EXISTS idx_history_model_name
                ON analysis_history(model_name);
            CREATE INDEX IF NOT EXISTS idx_history_source
                ON analysis_history(analysis_source);
            CREATE INDEX IF NOT EXISTS idx_history_status
                ON analysis_history(prediction_status);
            CREATE INDEX IF NOT EXISTS idx_history_probability
                ON analysis_history(risk_probability DESC, analyzed_at_epoch DESC);
            CREATE INDEX IF NOT EXISTS idx_history_commit_sha
                ON analysis_history(commit_sha);
            CREATE INDEX IF NOT EXISTS idx_history_idempotency
                ON analysis_history(idempotency_key, repository_id, commit_sha)
                WHERE idempotency_key IS NOT NULL;

            CREATE TABLE IF NOT EXISTS sync_metadata (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                jsonl_size INTEGER NOT NULL,
                jsonl_mtime_ns INTEGER NOT NULL,
                synced_offset INTEGER NOT NULL,
                head_hash TEXT NOT NULL,
                repos_hash TEXT NOT NULL DEFAULT ''
            );
            """
        )

    @staticmethod
    def _record_to_row_params(
        item: dict[str, Any],
        repo_name_map: dict[str, str] | None = None,
    ) -> tuple[Any, ...]:
        repo_id = str(item["repository_id"])
        raw_repo_name = item.get("repository_name")
        repo_name = (
            str(raw_repo_name).strip()
            if isinstance(raw_repo_name, str) and raw_repo_name.strip()
            else (repo_name_map.get(repo_id) if repo_name_map else None)
        )
        raw_sha = item.get("commit_sha")
        commit_sha = str(raw_sha).strip().lower() if isinstance(raw_sha, str) and raw_sha.strip() else None
        raw_short = item.get("short_sha")
        short_sha = (
            str(raw_short).strip().lower()
            if isinstance(raw_short, str) and raw_short.strip()
            else (commit_sha[:10] if commit_sha else None)
        )
        raw_analyzed = item.get("analyzed_at_utc")
        analyzed_at_utc = (
            normalize_utc_timestamp(raw_analyzed)
            if isinstance(raw_analyzed, str)
            else None
        )
        analyzed_at_epoch = _parse_utc_epoch(analyzed_at_utc)
        raw_commit_ts = item.get("commit_timestamp_utc")
        commit_ts_utc = (
            normalize_utc_timestamp(raw_commit_ts)
            if isinstance(raw_commit_ts, str)
            else None
        )
        raw_cat = item.get("risk_category")
        canonical_cat = (
            _CANONICAL_TIER_MAP.get(raw_cat.lower())
            if isinstance(raw_cat, str)
            else None
        )
        tier_rank = _RISK_TIER_RANK.get(canonical_cat) if canonical_cat else None
        prob = (
            float(item["risk_probability"])
            if "risk_probability" in item and item["risk_probability"] is not None
            else None
        )
        pred_cls = (
            int(item["predicted_class"])
            if "predicted_class" in item and item["predicted_class"] is not None
            else None
        )
        raw_source = item.get("analysis_source")
        source = (
            str(raw_source).lower()
            if isinstance(raw_source, str) and raw_source.lower() in _VALID_ANALYSIS_SOURCES
            else "unknown"
        )
        raw_status = item.get("prediction_status")
        pred_status = (
            str(raw_status).lower()
            if isinstance(raw_status, str) and raw_status.lower() == "succeeded"
            else "succeeded"
        )
        analysis_id = (
            str(item["analysis_id"]).strip()
            if isinstance(item.get("analysis_id"), str) and item["analysis_id"].strip()
            else None
        )
        raw_idem = item.get("idempotency_key")
        idem = (
            str(raw_idem).strip()
            if isinstance(raw_idem, str) and raw_idem.strip()
            else None
        )
        model_name = (
            str(item["model_name"]).strip()
            if isinstance(item.get("model_name"), str) and item["model_name"].strip()
            else None
        )
        model_version = (
            str(item["model_version"]).strip()
            if isinstance(item.get("model_version"), str) and item["model_version"].strip()
            else None
        )
        headline = (
            str(item["message_headline"])
            if item.get("message_headline") is not None
            else None
        )
        author = (
            str(item["author_name"])
            if item.get("author_name") is not None
            else None
        )
        return (
            analysis_id,
            repo_id,
            repo_name,
            commit_sha,
            short_sha,
            headline,
            author,
            analyzed_at_utc,
            analyzed_at_epoch,
            commit_ts_utc,
            prob,
            canonical_cat,
            tier_rank,
            pred_cls,
            model_name,
            model_version,
            source,
            pred_status,
            idem,
            json.dumps(item, ensure_ascii=False),
        )

    _INSERT_SQL = """
        INSERT INTO analysis_history (
            analysis_id, repository_id, repository_name, commit_sha, short_sha,
            message_headline, author_name, analyzed_at_utc, analyzed_at_epoch,
            commit_timestamp_utc, risk_probability, risk_category, risk_tier_rank,
            predicted_class, model_name, model_version, analysis_source,
            prediction_status, idempotency_key, record_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    def _stream_jsonl_into_db(
        self,
        conn: sqlite3.Connection,
        *,
        start_offset: int,
        repo_name_map: dict[str, str] | None,
    ) -> int:
        malformed = 0
        invalid_records = 0
        batch: list[tuple[Any, ...]] = []
        last_complete_offset = start_offset

        with self.history_path.open("rb") as fh:
            if start_offset > 0:
                fh.seek(start_offset)
            while True:
                raw_line = fh.readline()
                if not raw_line:
                    break
                if raw_line.endswith(b"\n"):
                    last_complete_offset = fh.tell()
                stripped = raw_line.decode("utf-8", errors="replace").strip()
                if not stripped:
                    continue
                try:
                    item = json.loads(stripped)
                except ValueError:
                    malformed += 1
                    logger.warning("Skipping malformed JSONL line in %s", self.history_path.name)
                    continue
                if not isinstance(item, dict):
                    continue
                if not _validate_record_integrity(item):
                    invalid_records += 1
                    continue
                batch.append(self._record_to_row_params(item, repo_name_map=repo_name_map))
                if len(batch) >= _SYNC_BATCH_SIZE:
                    conn.executemany(
                        self._INSERT_SQL.replace("INSERT INTO", "INSERT OR IGNORE INTO", 1),
                        batch,
                    )
                    batch.clear()

        if batch:
            conn.executemany(
                self._INSERT_SQL.replace("INSERT INTO", "INSERT OR IGNORE INTO", 1),
                batch,
            )
            batch.clear()

        if malformed or invalid_records:
            logger.warning(
                "Skipped %d malformed and %d invalid record(s) in %s",
                malformed,
                invalid_records,
                self.history_path.name,
            )
        return last_complete_offset

    def _backfill_repo_names(
        self,
        conn: sqlite3.Connection,
        repo_name_map: dict[str, str] | None,
    ) -> None:
        if not repo_name_map:
            return
        for rid, full_name in repo_name_map.items():
            if rid and full_name:
                conn.execute(
                    """
                    UPDATE analysis_history
                    SET repository_name = ?
                    WHERE repository_id = ? AND (repository_name IS NULL OR repository_name = '')
                    """,
                    (full_name, rid),
                )

    def _sync_sqlite_locked(
        self,
        conn: sqlite3.Connection,
        *,
        repo_name_map: dict[str, str] | None = None,
    ) -> None:
        self._init_schema(conn)
        repos_hash = _hash_repo_map(repo_name_map)

        if not self.history_path.exists():
            conn.execute("DELETE FROM analysis_history")
            conn.execute("DELETE FROM sync_metadata")
            conn.commit()
            return

        stat = self.history_path.stat()
        st_size = int(stat.st_size)
        st_mtime_ns = int(stat.st_mtime_ns)
        head_hash = _file_head_hash(self.history_path)

        meta = conn.execute(
            "SELECT jsonl_size, jsonl_mtime_ns, synced_offset, head_hash, repos_hash FROM sync_metadata WHERE id = 1"
        ).fetchone()

        if meta is not None:
            same_size = int(meta["jsonl_size"]) == st_size
            same_mtime = int(meta["jsonl_mtime_ns"]) == st_mtime_ns
            same_head = str(meta["head_hash"]) == head_hash
            if same_size and same_mtime and same_head:
                if repos_hash and str(meta["repos_hash"]) != repos_hash:
                    self._backfill_repo_names(conn, repo_name_map)
                    conn.execute(
                        "UPDATE sync_metadata SET repos_hash = ? WHERE id = 1",
                        (repos_hash,),
                    )
                    conn.commit()
                return

            if (
                int(meta["synced_offset"]) > 0
                and st_size > int(meta["jsonl_size"])
                and same_head
            ):
                new_offset = self._stream_jsonl_into_db(
                    conn,
                    start_offset=int(meta["synced_offset"]),
                    repo_name_map=repo_name_map,
                )
                if repos_hash and str(meta["repos_hash"]) != repos_hash:
                    self._backfill_repo_names(conn, repo_name_map)
                conn.execute(
                    """
                    UPDATE sync_metadata
                    SET jsonl_size = ?, jsonl_mtime_ns = ?, synced_offset = ?, head_hash = ?, repos_hash = ?
                    WHERE id = 1
                    """,
                    (st_size, st_mtime_ns, new_offset, head_hash, repos_hash),
                )
                conn.commit()
                return

        conn.execute("DELETE FROM analysis_history")
        new_offset = self._stream_jsonl_into_db(
            conn, start_offset=0, repo_name_map=repo_name_map
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO sync_metadata (id, jsonl_size, jsonl_mtime_ns, synced_offset, head_hash, repos_hash)
            VALUES (1, ?, ?, ?, ?, ?)
            """,
            (st_size, st_mtime_ns, new_offset, head_hash, repos_hash),
        )
        conn.commit()

    def _find_existing_duplicate_locked(
        self,
        conn: sqlite3.Connection,
        *,
        analysis_id: str | None,
        idempotency_key: str | None,
        repository_id: str,
        commit_sha: str | None,
    ) -> dict[str, Any] | None:
        if analysis_id:
            row = conn.execute(
                "SELECT record_json FROM analysis_history WHERE analysis_id = ? LIMIT 1",
                (analysis_id,),
            ).fetchone()
            if row is not None:
                return json.loads(row["record_json"])

        if idempotency_key:
            row = conn.execute(
                """
                SELECT record_json
                FROM analysis_history
                WHERE idempotency_key = ?
                  AND repository_id = ?
                  AND COALESCE(commit_sha, '') = COALESCE(?, '')
                LIMIT 1
                """,
                (idempotency_key, repository_id, commit_sha.lower() if commit_sha else None),
            ).fetchone()
            if row is not None:
                return json.loads(row["record_json"])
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

        analysis_id = (
            str(payload["analysis_id"]).strip()
            if isinstance(payload.get("analysis_id"), str) and payload["analysis_id"].strip()
            else None
        )
        idempotency_key = (
            str(payload["idempotency_key"]).strip()
            if isinstance(payload.get("idempotency_key"), str) and payload["idempotency_key"].strip()
            else None
        )
        repo_id = str(payload["repository_id"])
        raw_commit_sha = payload.get("commit_sha")
        commit_sha = str(raw_commit_sha).strip().lower() if raw_commit_sha is not None else None

        try:
            with _STORE_LOCK:
                with closing(self._connect()) as conn:
                    self._sync_sqlite_locked(conn)
                    dup = self._find_existing_duplicate_locked(
                        conn,
                        analysis_id=analysis_id,
                        idempotency_key=idempotency_key,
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

                    conn.execute(self._INSERT_SQL, self._record_to_row_params(payload))
                    stat = self.history_path.stat()
                    head_hash = _file_head_hash(self.history_path)
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO sync_metadata (id, jsonl_size, jsonl_mtime_ns, synced_offset, head_hash, repos_hash)
                        VALUES (1, ?, ?, ?, ?, COALESCE((SELECT repos_hash FROM sync_metadata WHERE id = 1), ''))
                        """,
                        (int(stat.st_size), int(stat.st_mtime_ns), int(stat.st_size), head_hash),
                    )
                    conn.commit()
                    return True
        except AppError:
            raise
        except (OSError, sqlite3.Error) as exc:
            logger.exception("Failed to append prediction history record.")
            raise AppError(
                code="history_persistence_failed",
                message="Unable to persist commit analysis record to backend storage.",
                status_code=503,
            ) from exc

    def query_records(
        self,
        *,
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
        repo_name_map: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Search, filter, sort, paginate, and summarize persisted history via indexed SQLite."""
        clean_search = _validate_clean_text_param(
            search, code="invalid_history_query", field_name="search"
        )
        clean_model = _validate_clean_text_param(
            model_name, code="invalid_history_query", field_name="model_name"
        )

        normalized_tier: str | None = None
        if risk_tier is not None and risk_tier.strip():
            tier_upper = risk_tier.strip().upper()
            if tier_upper not in _VALID_RISK_FILTERS:
                raise AppError(
                    code="invalid_history_query",
                    message=(
                        f"Unsupported risk_tier '{risk_tier}'. "
                        "Supported values: HIGH, MEDIUM, LOW, CRITICAL."
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            normalized_tier = tier_upper

        normalized_source: str | None = None
        if analysis_source is not None and analysis_source.strip():
            src_lower = analysis_source.strip().lower()
            if src_lower not in _VALID_ANALYSIS_SOURCES:
                raise AppError(
                    code="invalid_history_query",
                    message=(
                        f"Unsupported analysis_source '{analysis_source}'. "
                        "Supported values: predict, analyze, unknown."
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            normalized_source = src_lower

        normalized_status: str | None = None
        if prediction_status is not None and prediction_status.strip():
            st_lower = prediction_status.strip().lower()
            if st_lower not in _VALID_PREDICTION_STATUSES:
                raise AppError(
                    code="invalid_history_query",
                    message=(
                        f"Unsupported prediction_status '{prediction_status}'. "
                        "Supported values: succeeded, failed."
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            normalized_status = st_lower

        norm_date_from, from_epoch = parse_date_boundary(date_from, end_of_day=False)
        norm_date_to, to_epoch = parse_date_boundary(date_to, end_of_day=True)
        if from_epoch is not None and to_epoch is not None and from_epoch > to_epoch:
            raise AppError(
                code="invalid_date_range",
                message="'date_from' must not be later than 'date_to'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        clean_sort_by = (sort_by or "analyzed_at_utc").strip().lower()
        if clean_sort_by not in _VALID_SORT_FIELDS:
            raise AppError(
                code="invalid_sort_parameter",
                message=(
                    f"Unsupported sort_by '{sort_by}'. Supported fields: "
                    "analyzed_at_utc, risk_probability, risk_tier, repository_name."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        clean_sort_order = (sort_order or "desc").strip().lower()
        if clean_sort_order not in _VALID_SORT_ORDERS:
            raise AppError(
                code="invalid_sort_parameter",
                message=f"Unsupported sort_order '{sort_order}'. Supported values: asc, desc.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        raw_size = page_size if page_size is not None else (limit if limit is not None else _DEFAULT_LIMIT)
        if raw_size < 1 or raw_size > _MAX_HARD_LIMIT:
            raise AppError(
                code="invalid_pagination",
                message=f"Page size must be between 1 and {_MAX_HARD_LIMIT}.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        bounded_limit = int(raw_size)

        if page is not None:
            if page < 1:
                raise AppError(
                    code="invalid_pagination",
                    message="Page number must be >= 1.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            resolved_page = int(page)
            bounded_offset = (resolved_page - 1) * bounded_limit
        else:
            raw_offset = 0 if offset is None else int(offset)
            if raw_offset < 0:
                raise AppError(
                    code="invalid_pagination",
                    message="Offset must be >= 0.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            bounded_offset = raw_offset
            resolved_page = (bounded_offset // bounded_limit) + 1

        filters_active = any(
            x is not None
            for x in (
                repository_id,
                clean_search,
                normalized_tier,
                clean_model,
                normalized_source,
                normalized_status,
                norm_date_from,
                norm_date_to,
            )
        )
        applied_filters = {
            "repository_id": repository_id,
            "search": clean_search,
            "risk_tier": normalized_tier,
            "model_name": clean_model,
            "analysis_source": normalized_source,
            "prediction_status": normalized_status,
            "date_from": norm_date_from,
            "date_to": norm_date_to,
            "sort_by": clean_sort_by,
            "sort_order": clean_sort_order,
        }
        scope = "filtered" if filters_active else "all"

        clauses: list[str] = []
        params: list[Any] = []

        if repository_id:
            clauses.append("repository_id = ?")
            params.append(repository_id)

        if clean_search:
            like_val = f"%{_escape_like_pattern(clean_search.lower())}%"
            clauses.append(
                "("
                "LOWER(COALESCE(repository_name, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(repository_id, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(commit_sha, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(short_sha, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(message_headline, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(model_name, '')) LIKE ? ESCAPE '\\'"
                ")"
            )
            params.extend([like_val] * 6)

        if normalized_tier == "HIGH":
            clauses.append("risk_category IN ('High', 'Critical')")
        elif normalized_tier == "CRITICAL":
            clauses.append("risk_category = 'Critical'")
        elif normalized_tier == "MEDIUM":
            clauses.append("risk_category = 'Medium'")
        elif normalized_tier == "LOW":
            clauses.append("risk_category = 'Low'")

        if clean_model:
            clauses.append("LOWER(COALESCE(model_name, '')) = LOWER(?)")
            params.append(clean_model)

        if normalized_source:
            clauses.append("LOWER(analysis_source) = ?")
            params.append(normalized_source)

        if normalized_status:
            clauses.append("LOWER(prediction_status) = ?")
            params.append(normalized_status)

        if from_epoch is not None:
            clauses.append("analyzed_at_epoch IS NOT NULL AND analyzed_at_epoch >= ?")
            params.append(from_epoch)

        if to_epoch is not None:
            clauses.append("analyzed_at_epoch IS NOT NULL AND analyzed_at_epoch <= ?")
            params.append(to_epoch)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        direction = "ASC" if clean_sort_order == "asc" else "DESC"

        if clean_sort_by == "analyzed_at_utc":
            order_sql = (
                f"CASE WHEN analyzed_at_epoch IS NULL THEN 1 ELSE 0 END ASC, "
                f"analyzed_at_epoch {direction}, seq_no {direction}, "
                f"COALESCE(analysis_id, '') ASC"
            )
        elif clean_sort_by == "risk_probability":
            order_sql = (
                f"CASE WHEN risk_probability IS NULL THEN 1 ELSE 0 END ASC, "
                f"risk_probability {direction}, analyzed_at_epoch DESC, seq_no DESC, "
                f"COALESCE(analysis_id, '') ASC"
            )
        elif clean_sort_by == "risk_tier":
            order_sql = (
                f"CASE WHEN risk_tier_rank IS NULL THEN 1 ELSE 0 END ASC, "
                f"risk_tier_rank {direction}, COALESCE(risk_probability, -1.0) {direction}, "
                f"analyzed_at_epoch DESC, seq_no DESC, COALESCE(analysis_id, '') ASC"
            )
        else:
            order_sql = (
                f"LOWER(COALESCE(NULLIF(repository_name, ''), repository_id)) {direction}, "
                f"analyzed_at_epoch DESC, seq_no DESC, COALESCE(analysis_id, '') ASC"
            )

        try:
            with _STORE_LOCK:
                if not self.history_path.exists() and not self.db_path.exists():
                    return {
                        "total_count": 0,
                        "returned_count": 0,
                        "limit": bounded_limit,
                        "offset": bounded_offset,
                        "page": resolved_page,
                        "page_size": bounded_limit,
                        "total_pages": 0,
                        "has_more": False,
                        "has_next_page": False,
                        "has_previous_page": False,
                        "records": [],
                        "applied_filters": applied_filters,
                        "summary": _empty_summary(scope),
                    }

                with closing(self._connect()) as conn:
                    self._sync_sqlite_locked(conn, repo_name_map=repo_name_map)

                    summary_row = conn.execute(
                        f"""
                        SELECT
                            COUNT(*) AS total_records,
                            COALESCE(SUM(CASE WHEN risk_category IN ('High', 'Critical') THEN 1 ELSE 0 END), 0) AS high_risk_count,
                            COALESCE(SUM(CASE WHEN risk_category = 'Critical' THEN 1 ELSE 0 END), 0) AS critical_risk_count,
                            COALESCE(SUM(CASE WHEN risk_category = 'Medium' THEN 1 ELSE 0 END), 0) AS medium_risk_count,
                            COALESCE(SUM(CASE WHEN risk_category = 'Low' THEN 1 ELSE 0 END), 0) AS low_risk_count,
                            COUNT(DISTINCT repository_id) AS distinct_repositories,
                            COUNT(DISTINCT CASE WHEN commit_sha IS NOT NULL AND commit_sha != '' THEN LOWER(commit_sha) END) AS distinct_commits
                        FROM analysis_history
                        {where_sql}
                        """,
                        params,
                    ).fetchone()

                    total_count = int(summary_row["total_records"]) if summary_row else 0
                    total_pages = (
                        math.ceil(total_count / bounded_limit) if total_count > 0 else 0
                    )

                    page_rows = conn.execute(
                        f"""
                        SELECT record_json, repository_name
                        FROM analysis_history
                        {where_sql}
                        ORDER BY {order_sql}
                        LIMIT ? OFFSET ?
                        """,
                        [*params, bounded_limit, bounded_offset],
                    ).fetchall()
        except AppError:
            raise
        except (OSError, sqlite3.Error) as exc:
            logger.exception("Failed to query analysis history store.")
            raise AppError(
                code="history_read_failed",
                message="Unable to read persisted commit analysis history.",
                status_code=503,
            ) from exc

        records: list[dict[str, Any]] = []
        for db_row in page_rows:
            item = json.loads(db_row["record_json"])
            if not item.get("repository_name") and db_row["repository_name"]:
                item["repository_name"] = db_row["repository_name"]
            records.append(item)

        has_more = (bounded_offset + len(records)) < total_count
        has_previous_page = resolved_page > 1 and total_pages > 0

        summary = {
            "total_records": total_count,
            "high_risk_count": int(summary_row["high_risk_count"]) if summary_row else 0,
            "critical_risk_count": int(summary_row["critical_risk_count"]) if summary_row else 0,
            "medium_risk_count": int(summary_row["medium_risk_count"]) if summary_row else 0,
            "low_risk_count": int(summary_row["low_risk_count"]) if summary_row else 0,
            "distinct_repositories": int(summary_row["distinct_repositories"]) if summary_row else 0,
            "distinct_commits": int(summary_row["distinct_commits"]) if summary_row else 0,
            "scope": scope,
        }

        return {
            "total_count": total_count,
            "returned_count": len(records),
            "limit": bounded_limit,
            "offset": bounded_offset,
            "page": resolved_page,
            "page_size": bounded_limit,
            "total_pages": total_pages,
            "has_more": has_more,
            "has_next_page": has_more,
            "has_previous_page": has_previous_page,
            "records": records,
            "applied_filters": applied_filters,
            "summary": summary,
        }

    def list_records(
        self,
        *,
        repository_id: str | None = None,
        limit: int = _DEFAULT_LIMIT,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Backward-compatible wrapper returning (paged_records, total_count)."""
        bounded_limit = max(1, min(int(limit), _MAX_HARD_LIMIT))
        bounded_offset = max(0, int(offset))
        result = self.query_records(
            repository_id=repository_id,
            limit=bounded_limit,
            offset=bounded_offset,
        )
        return result["records"], int(result["total_count"])
