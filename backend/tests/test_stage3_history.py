"""Phase 8.14 Stage 3: bounded JSONL history store tests."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

from app.core.exceptions import AppError
from storage.history_store import AnalysisHistoryStore, _MAX_HARD_LIMIT


def _store(path: Path) -> AnalysisHistoryStore:
    return AnalysisHistoryStore(path / "analysis_history.jsonl")


def _write_records(store: AnalysisHistoryStore, n: int) -> list[str]:
    shas = []
    for i in range(n):
        sha = f"{i:040x}"
        store.append_record({
            "analysis_id": f"anl-{i:08x}",
            "repository_id": "fastapi",
            "commit_sha": sha,
            "risk_probability": 0.1 * (i % 10),
            "risk_category": "low",
        })
        shas.append(sha)
    return shas


def test_empty_store_returns_empty_tuple(tmp_path: Path) -> None:
    records, total = _store(tmp_path).list_records()
    assert records == []
    assert total == 0


def test_basic_append_and_retrieve(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _write_records(store, 5)
    records, total = store.list_records()
    assert total == 5
    assert len(records) == 5
    # Newest first: last-written SHA comes first
    assert records[0]["commit_sha"] == f"{4:040x}"


def test_limit_caps_returned_records(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _write_records(store, 50)
    records, total = store.list_records(limit=10)
    assert total == 50
    assert len(records) == 10


def test_hard_limit_enforced(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _write_records(store, _MAX_HARD_LIMIT + 50)
    records, total = store.list_records(limit=_MAX_HARD_LIMIT + 50)
    assert len(records) == _MAX_HARD_LIMIT
    assert total == _MAX_HARD_LIMIT + 50


def test_offset_pagination(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _write_records(store, 20)
    page1, total = store.list_records(limit=5, offset=0)
    page2, _ = store.list_records(limit=5, offset=5)
    assert len(page1) == 5
    assert len(page2) == 5
    assert total == 20
    # Pages must not overlap
    shas_p1 = {r["commit_sha"] for r in page1}
    shas_p2 = {r["commit_sha"] for r in page2}
    assert shas_p1.isdisjoint(shas_p2)
    # Offset past end returns empty slice
    empty, t = store.list_records(limit=5, offset=100)
    assert empty == []
    assert t == 20


def test_repository_id_filter(tmp_path: Path) -> None:
    store = _store(tmp_path)
    for i in range(5):
        store.append_record({"repository_id": "fastapi", "commit_sha": f"fa{i:039x}"})
    for i in range(3):
        store.append_record({"repository_id": "other-repo", "commit_sha": f"ot{i:039x}"})
    fa_records, fa_total = store.list_records(repository_id="fastapi")
    assert fa_total == 5
    assert len(fa_records) == 5
    other_records, other_total = store.list_records(repository_id="other-repo")
    assert other_total == 3
    assert len(other_records) == 3


def test_malformed_lines_skipped(tmp_path: Path) -> None:
    path = tmp_path / "analysis_history.jsonl"
    store = AnalysisHistoryStore(path)
    store.append_record({"repository_id": "fastapi", "commit_sha": "aaa"})
    # Inject malformed lines directly
    with path.open("a", encoding="utf-8") as fh:
        fh.write("not-valid-json\n")
        fh.write("{broken:\n")
        fh.write("\n")
    store.append_record({"repository_id": "fastapi", "commit_sha": "bbb"})
    records, total = store.list_records()
    # Only 2 valid records; malformed are silently skipped
    assert total == 2
    assert len(records) == 2
    shas = {r["commit_sha"] for r in records}
    assert shas == {"aaa", "bbb"}


def test_non_dict_lines_skipped(tmp_path: Path) -> None:
    path = tmp_path / "analysis_history.jsonl"
    store = AnalysisHistoryStore(path)
    with path.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps([1, 2, 3]) + "\n")  # list, not dict
        fh.write(json.dumps({"repository_id": "fastapi", "commit_sha": "good"}) + "\n")
    records, total = store.list_records()
    assert total == 1
    assert records[0]["commit_sha"] == "good"


def test_concurrent_append_and_read(tmp_path: Path) -> None:
    """Writers and readers must not corrupt the JSONL file."""
    store = _store(tmp_path)
    errors: list[Exception] = []
    barrier = threading.Barrier(6)

    def writer(idx: int) -> None:
        try:
            barrier.wait(timeout=5)
            for j in range(10):
                store.append_record({
                    "repository_id": "fastapi",
                    "commit_sha": f"{idx*100+j:040x}",
                })
        except Exception as exc:
            errors.append(exc)

    def reader() -> None:
        try:
            barrier.wait(timeout=5)
            for _ in range(5):
                store.list_records(limit=10)
                time.sleep(0.001)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
    threads += [threading.Thread(target=reader) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)

    assert not errors, f"Concurrent errors: {errors}"
    # All 40 appended records should be readable
    final_records, final_total = store.list_records(limit=_MAX_HARD_LIMIT)
    assert final_total == 40


def test_missing_file_returns_empty(tmp_path: Path) -> None:
    store = AnalysisHistoryStore(tmp_path / "nonexistent.jsonl")
    records, total = store.list_records()
    assert records == []
    assert total == 0
