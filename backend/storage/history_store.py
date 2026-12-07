"""Lightweight thread-safe JSONL store for real prediction and analysis history."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any

_WRITE_LOCK = threading.Lock()


class AnalysisHistoryStore:
    """Persists and reads real prediction/analysis records without demo fabrication."""

    def __init__(self, history_path: Path) -> None:
        self.history_path = history_path

    def append_record(self, record: dict[str, Any]) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with _WRITE_LOCK:
            with self.history_path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(line)

    def list_records(
        self,
        *,
        repository_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if not self.history_path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with self.history_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped:
                    continue
                item = json.loads(stripped)
                if repository_id and item.get("repository_id") != repository_id:
                    continue
                rows.append(item)
        rows.reverse()
        return rows[: max(1, limit)]
