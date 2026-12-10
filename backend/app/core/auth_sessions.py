from __future__ import annotations

import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class SQLiteSessionStore:
    """Persistent, process-safe server-side sessions for the application."""

    def __init__(self, database_path: Path, ttl_seconds: int = 604800) -> None:
        self.database_path = database_path
        self.ttl_seconds = max(300, int(ttl_seconds))
        self._lock = threading.RLock()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    session_id TEXT PRIMARY KEY,
                    expires_at TEXT NOT NULL,
                    profile_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_auth_sessions_expires "
                "ON auth_sessions(expires_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @classmethod
    def _iso(cls, value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat()

    def create(self, profile: dict[str, Any]) -> tuple[str, datetime]:
        session_id = secrets.token_urlsafe(32)
        now = self._utc_now()
        expires = now + timedelta(seconds=self.ttl_seconds)
        import json

        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO auth_sessions
                    (session_id, expires_at, profile_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    self._iso(expires),
                    json.dumps(profile, separators=(",", ":")),
                    self._iso(now),
                    self._iso(now),
                ),
            )
        return session_id, expires

    def get(self, session_id: str | None) -> dict[str, Any] | None:
        if not session_id:
            return None
        now = self._utc_now()
        import json

        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT expires_at, profile_json FROM auth_sessions "
                "WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            try:
                expires = datetime.fromisoformat(row["expires_at"])
            except ValueError:
                connection.execute(
                    "DELETE FROM auth_sessions WHERE session_id = ?", (session_id,)
                )
                return None
            if expires <= now:
                connection.execute(
                    "DELETE FROM auth_sessions WHERE session_id = ?", (session_id,)
                )
                return None
            try:
                profile = json.loads(row["profile_json"])
            except json.JSONDecodeError:
                connection.execute(
                    "DELETE FROM auth_sessions WHERE session_id = ?", (session_id,)
                )
                return None
            return profile if isinstance(profile, dict) else None

    def delete(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock, self._connect() as connection:
            connection.execute(
                "DELETE FROM auth_sessions WHERE session_id = ?", (session_id,)
            )

    def purge_expired(self) -> int:
        now = self._iso(self._utc_now())
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM auth_sessions WHERE expires_at <= ?", (now,)
            )
            return cursor.rowcount
