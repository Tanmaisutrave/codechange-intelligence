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


def test_duplicate_id_and_idempotency_key_prevent_accidental_duplicates(tmp_path: Path) -> None:
    store = _store(tmp_path)
    base_rec = {
        "analysis_id": "anl-0000000000000001",
        "repository_id": "fastapi",
        "commit_sha": "a" * 40,
        "risk_probability": 0.42,
        "risk_category": "Medium",
        "predicted_class": 0,
        "analyzed_at_utc": "2026-12-19T10:00:00Z",
        "idempotency_key": "req-key-123",
        "prediction_status": "succeeded",
    }
    assert store.append_record(base_rec) is True
    # Duplicate analysis_id is ignored safely
    assert store.append_record(base_rec) is False
    # Same idempotency_key + repo + sha with new analysis_id is ignored safely
    assert (
        store.append_record({**base_rec, "analysis_id": "anl-0000000000000002"})
        is False
    )
    # Different idempotency_key / explicit repeated run is persisted with unique ID
    assert (
        store.append_record(
            {
                **base_rec,
                "analysis_id": "anl-0000000000000003",
                "idempotency_key": "req-key-456",
            }
        )
        is True
    )
    # Re-instantiate store to simulate process restart
    restarted_store = _store(tmp_path)
    records, total = restarted_store.list_records()
    assert total == 2
    assert [r["analysis_id"] for r in records] == [
        "anl-0000000000000003",
        "anl-0000000000000001",
    ]


@pytest.mark.parametrize("bad_prob", [-0.01, 1.01, float("nan"), float("inf"), True, "0.5"])
def test_invalid_probability_rejected_on_append_and_skipped_on_read(
    tmp_path: Path, bad_prob: object
) -> None:
    store = _store(tmp_path)
    with pytest.raises(AppError) as exc_info:
        store.append_record(
            {
                "analysis_id": "anl-badprob",
                "repository_id": "fastapi",
                "commit_sha": "b" * 40,
                "risk_probability": bad_prob,
                "risk_category": "Low",
            }
        )
    assert exc_info.value.code == "invalid_history_record"

    # Inject corrupted JSONL line manually and verify list_records filters it out
    assert store.append_record(
        {
            "analysis_id": "anl-goodprob",
            "repository_id": "fastapi",
            "commit_sha": "c" * 40,
            "risk_probability": 0.25,
            "risk_category": "Low",
        }
    )
    with store.history_path.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "analysis_id": "anl-corrupt",
                    "repository_id": "fastapi",
                    "commit_sha": "d" * 40,
                    "risk_probability": 1.8,
                    "risk_category": "Critical",
                }
            )
            + "\n"
        )
    records, total = store.list_records()
    assert total == 1
    assert [r["analysis_id"] for r in records] == ["anl-goodprob"]


def test_failed_status_rejected_and_timestamps_normalized_to_utc(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with pytest.raises(AppError):
        store.append_record(
            {
                "analysis_id": "anl-failed",
                "repository_id": "fastapi",
                "commit_sha": "e" * 40,
                "risk_probability": 0.5,
                "risk_category": "Medium",
                "prediction_status": "failed",
            }
        )

    assert store.append_record(
        {
            "analysis_id": "anl-tz",
            "repository_id": "fastapi",
            "commit_sha": "f" * 40,
            "risk_probability": 0.15,
            "risk_category": "Low",
            "analyzed_at_utc": "2026-12-19T15:30:00+05:30",
            "commit_timestamp_utc": "2026-12-18T12:00:00Z",
        }
    )
    records, _ = store.list_records()
    assert records[0]["analyzed_at_utc"] == "2026-12-19T10:00:00+00:00"
    assert records[0]["commit_timestamp_utc"] == "2026-12-18T12:00:00+00:00"
