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


def _seed_rich_history(store: AnalysisHistoryStore) -> list[dict[str, object]]:
    sample = [
        {
            "analysis_id": "anl-h1",
            "repository_id": "fastapi",
            "repository_name": "fastapi/fastapi",
            "commit_sha": "1111111111111111111111111111111111111111",
            "short_sha": "1111111111",
            "message_headline": "fix: 100% guard in oauth_client",
            "risk_probability": 0.91,
            "risk_category": "Critical",
            "predicted_class": 1,
            "model_name": "random_forest",
            "model_version": "0.1.0",
            "analysis_source": "analyze",
            "prediction_status": "succeeded",
            "analyzed_at_utc": "2026-12-15T10:00:00+00:00",
        },
        {
            "analysis_id": "anl-h2",
            "repository_id": "fastapi",
            "repository_name": "fastapi/fastapi",
            "commit_sha": "1111111111111111111111111111111111111111",
            "short_sha": "1111111111",
            "message_headline": "fix: 100% guard in oauth_client",
            "risk_probability": 0.74,
            "risk_category": "High",
            "predicted_class": 1,
            "model_name": "xgboost_exp",
            "model_version": "0.2.0",
            "analysis_source": "predict",
            "prediction_status": "succeeded",
            "analyzed_at_utc": "2026-12-16T12:00:00+00:00",
        },
        {
            "analysis_id": "anl-m1",
            "repository_id": "encode-httpx",
            "repository_name": "encode/httpx",
            "commit_sha": "2222222222222222222222222222222222222222",
            "short_sha": "2222222222",
            "message_headline": "perf: pool keepalive connections",
            "risk_probability": 0.52,
            "risk_category": "Medium",
            "predicted_class": 0,
            "model_name": "random_forest",
            "model_version": "0.1.0",
            "analysis_source": "analyze",
            "prediction_status": "succeeded",
            "analyzed_at_utc": "2026-12-16T12:00:00+00:00",
        },
        {
            "analysis_id": "anl-l1",
            "repository_id": "pallets-markupsafe",
            "repository_name": None,
            "commit_sha": "3333333333333333333333333333333333333333",
            "short_sha": "3333333333",
            "message_headline": "docs: clarify escape helper",
            "risk_probability": 0.14,
            "risk_category": "Low",
            "predicted_class": 0,
            "model_name": "random_forest",
            "model_version": "0.1.0",
            "analysis_source": "predict",
            "prediction_status": "succeeded",
            "analyzed_at_utc": "2026-12-18T18:30:00+05:30",
        },
        {
            "analysis_id": "anl-l2",
            "repository_id": "alpha-repo",
            "commit_sha": "4444444444444444444444444444444444444444",
            "message_headline": "chore: update metadata",
            "risk_category": "Low",
            "model_name": "logistic_regression",
            "analysis_source": "unknown",
            "prediction_status": "succeeded",
        },
    ]
    for rec in sample:
        assert store.append_record(rec) is True
    return sample


def test_query_search_case_insensitive_and_like_escaping(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_rich_history(store)

    # Search by repository name (case-insensitive)
    res_repo = store.query_records(search="ENCODE/HTTPX")
    assert [r["analysis_id"] for r in res_repo["records"]] == ["anl-m1"]

    # Search by partial commit SHA
    res_sha = store.query_records(search="22222222")
    assert [r["analysis_id"] for r in res_sha["records"]] == ["anl-m1"]

    # Search with literal LIKE wildcards '%' and '_' must not match unrelated records
    res_pct = store.query_records(search="100%")
    assert {r["analysis_id"] for r in res_pct["records"]} == {"anl-h1", "anl-h2"}

    res_under = store.query_records(search="oauth_client")
    assert {r["analysis_id"] for r in res_under["records"]} == {"anl-h1", "anl-h2"}

    res_no_wild = store.query_records(search="oauthXclient")
    assert res_no_wild["total_count"] == 0

    # Search by model name
    res_model = store.query_records(search="XGBOOST")
    assert [r["analysis_id"] for r in res_model["records"]] == ["anl-h2"]


def test_query_filters_combined_and_summary_distinct_counts(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_rich_history(store)

    # Full summary: anl-h1 and anl-h2 share the same commit_sha -> distinct_commits == 4
    full = store.query_records()
    assert full["summary"] == {
        "total_records": 5,
        "high_risk_count": 2,
        "critical_risk_count": 1,
        "medium_risk_count": 1,
        "low_risk_count": 2,
        "distinct_repositories": 4,
        "distinct_commits": 4,
        "scope": "all",
    }

    # Filter HIGH covers High + Critical; summary reflects filtered scope
    high_only = store.query_records(risk_tier="high")
    assert high_only["total_count"] == 2
    assert high_only["summary"]["high_risk_count"] == 2
    assert high_only["summary"]["critical_risk_count"] == 1
    assert high_only["summary"]["distinct_commits"] == 1
    assert high_only["summary"]["distinct_repositories"] == 1
    assert high_only["summary"]["scope"] == "filtered"

    # Filter CRITICAL strictly targets Critical
    crit_only = store.query_records(risk_tier="CRITICAL")
    assert [r["analysis_id"] for r in crit_only["records"]] == ["anl-h1"]

    # Date range with calendar dates (inclusive date_to) + combined model & source filters
    combo = store.query_records(
        repository_id="fastapi",
        risk_tier="HIGH",
        model_name="random_forest",
        analysis_source="analyze",
        date_from="2026-12-15",
        date_to="2026-12-15",
    )
    assert [r["analysis_id"] for r in combo["records"]] == ["anl-h1"]
    assert combo["summary"]["total_records"] == 1

    # prediction_status="failed" yields clean empty result (failures are never stored)
    failed = store.query_records(prediction_status="failed")
    assert failed["total_count"] == 0
    assert failed["records"] == []


def test_query_sorting_stability_and_pagination_bounds(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_rich_history(store)

    # Default sort (analyzed_at_utc desc): missing timestamp trails last; tied timestamps break deterministically
    default_res = store.query_records()
    ids_default = [r["analysis_id"] for r in default_res["records"]]
    assert ids_default == ["anl-l1", "anl-m1", "anl-h2", "anl-h1", "anl-l2"]

    # Sort by risk_probability desc
    prob_desc = store.query_records(sort_by="risk_probability", sort_order="desc")
    assert [r["analysis_id"] for r in prob_desc["records"]] == [
        "anl-h1",
        "anl-h2",
        "anl-m1",
        "anl-l1",
        "anl-l2",
    ]

    # Sort by risk_tier asc puts Low before Medium before High before Critical
    tier_asc = store.query_records(sort_by="risk_tier", sort_order="asc")
    assert [r["risk_category"] for r in tier_asc["records"]] == [
        "Low",
        "Low",
        "Medium",
        "High",
        "Critical",
    ]

    # Sort by repository_name asc (falls back to repository_id when repository_name missing)
    repo_asc = store.query_records(sort_by="repository_name", sort_order="asc")
    assert [r["analysis_id"] for r in repo_asc["records"]] == [
        "anl-l2",  # alpha-repo
        "anl-m1",  # encode/httpx
        "anl-h2",  # fastapi/fastapi newer
        "anl-h1",  # fastapi/fastapi older
        "anl-l1",  # pallets-markupsafe
    ]

    # Page/page_size navigation checks
    p1 = store.query_records(page=1, page_size=2)
    p2 = store.query_records(page=2, page_size=2)
    p3 = store.query_records(page=3, page_size=2)
    p4 = store.query_records(page=4, page_size=2)

    assert p1["total_count"] == 5
    assert p1["total_pages"] == 3
    assert p1["has_next_page"] is True
    assert p1["has_previous_page"] is False
    assert p2["has_next_page"] is True
    assert p2["has_previous_page"] is True
    assert p3["has_next_page"] is False
    assert p3["has_previous_page"] is True
    assert len(p3["records"]) == 1
    assert p4["records"] == []
    assert p4["has_next_page"] is False
    assert p4["has_previous_page"] is True


def test_query_validation_errors_and_sqlite_failure_propagation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path)
    _seed_rich_history(store)

    for kwargs in (
        {"risk_tier": "EXTREME"},
        {"analysis_source": "cli"},
        {"prediction_status": "queued"},
        {"search": "bad\x00query"},
        {"date_from": "not-a-date"},
        {"date_from": "2026-12-20", "date_to": "2026-12-10"},
        {"sort_by": "author_name"},
        {"sort_order": "random"},
        {"page": 0},
        {"page_size": _MAX_HARD_LIMIT + 1},
    ):
        with pytest.raises(AppError):
            store.query_records(**kwargs)  # type: ignore[arg-type]

    # Database error must surface loudly as 503 AppError rather than silently returning []
    import sqlite3

    def _broken_connect(_self: AnalysisHistoryStore) -> sqlite3.Connection:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(AnalysisHistoryStore, "_connect", _broken_connect)
    with pytest.raises(AppError) as exc_info:
        store.query_records()
    assert exc_info.value.code == "history_read_failed"
    assert exc_info.value.status_code == 503


def test_large_history_streaming_sync_and_no_reread_fast_path(tmp_path: Path) -> None:
    path = tmp_path / "analysis_history.jsonl"
    # Seed 1,200 lines directly into JSONL to exercise streaming sync + SQLite fast path
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for idx in range(1200):
            tier = "High" if idx % 10 == 0 else ("Medium" if idx % 5 == 0 else "Low")
            prob = 0.78 if tier == "High" else (0.45 if tier == "Medium" else 0.12)
            rec = {
                "analysis_id": f"anl-bulk-{idx:04d}",
                "repository_id": "fastapi" if idx % 2 == 0 else "encode-httpx",
                "repository_name": "fastapi/fastapi" if idx % 2 == 0 else "encode/httpx",
                "commit_sha": f"{idx % 300:040x}",
                "short_sha": f"{idx % 300:040x}"[:10],
                "message_headline": f"commit message batch item {idx}",
                "risk_probability": prob,
                "risk_category": tier,
                "predicted_class": 1 if tier == "High" else 0,
                "model_name": "random_forest",
                "analysis_source": "analyze" if idx % 3 == 0 else "predict",
                "prediction_status": "succeeded",
                "analyzed_at_utc": f"2026-12-{(idx % 28) + 1:02d}T12:00:00+00:00",
            }
            fh.write(json.dumps(rec) + "\n")

    store = AnalysisHistoryStore(path)
    first = store.query_records(repository_id="fastapi", risk_tier="HIGH", page=2, page_size=20)
    assert first["total_count"] == 120
    assert first["total_pages"] == 6
    assert first["returned_count"] == 20
    assert first["summary"]["distinct_commits"] <= 300
    assert first["summary"]["scope"] == "filtered"

    # Incremental external append is picked up cleanly
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(
            json.dumps(
                {
                    "analysis_id": "anl-bulk-tail",
                    "repository_id": "fastapi",
                    "repository_name": "fastapi/fastapi",
                    "commit_sha": "f" * 40,
                    "message_headline": "tail appended record",
                    "risk_probability": 0.93,
                    "risk_category": "Critical",
                    "predicted_class": 1,
                    "model_name": "random_forest",
                    "analysis_source": "predict",
                    "prediction_status": "succeeded",
                    "analyzed_at_utc": "2026-12-29T12:00:00+00:00",
                }
            )
            + "\n"
        )

    after_append = store.query_records(search="tail appended")
    assert after_append["total_count"] == 1
    assert after_append["records"][0]["analysis_id"] == "anl-bulk-tail"

    # Repeated query with unchanged JSONL must NOT re-stream JSONL
    original_stream = AnalysisHistoryStore._stream_jsonl_into_db
    stream_calls = 0

    def _counting_stream(*args: object, **kwargs: object) -> int:
        nonlocal stream_calls
        stream_calls += 1
        return original_stream(*args, **kwargs)  # type: ignore[arg-type]

    AnalysisHistoryStore._stream_jsonl_into_db = _counting_stream  # type: ignore[method-assign]
    try:
        cached_query = store.query_records(page=1, page_size=25)
    finally:
        AnalysisHistoryStore._stream_jsonl_into_db = original_stream  # type: ignore[method-assign]

    assert stream_calls == 0
    assert cached_query["total_count"] == 1201
    assert cached_query["summary"]["distinct_commits"] == 301


def test_single_record_and_exhaustive_tied_timestamp_pagination_sweep(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    store.append_record(
        {
            "analysis_id": "anl-single-1",
            "repository_id": "fastapi",
            "commit_sha": "1" * 40,
            "risk_probability": 0.42,
            "risk_category": "Medium",
            "analyzed_at_utc": "2026-12-19T10:00:00+00:00",
        }
    )
    single = store.query_records(page=1, page_size=25)
    assert single["total_count"] == 1
    assert single["total_pages"] == 1
    assert single["has_next_page"] is False
    assert single["has_previous_page"] is False

    # Add 24 more records sharing IDENTICAL timestamps and mixed risk tiers
    expected_ids = {"anl-single-1"}
    for idx in range(24):
        aid = f"anl-tied-{idx:02d}"
        expected_ids.add(aid)
        assert store.append_record(
            {
                "analysis_id": aid,
                "repository_id": "fastapi",
                "commit_sha": f"{idx + 2:040x}",
                "risk_probability": 0.78 if idx % 3 == 0 else 0.15,
                "risk_category": "High" if idx % 3 == 0 else "Low",
                "analyzed_at_utc": "2026-12-19T10:00:00+00:00",
            }
        )

    # Sweep every page with page_size=4 under tied-timestamp default sort:
    # every single record must appear exactly once (0 duplicates, 0 dropped).
    collected_ids: list[str] = []
    for p in range(1, 8):
        res = store.query_records(page=p, page_size=4)
        assert res["total_count"] == 25
        assert res["total_pages"] == 7
        collected_ids.extend(str(r["analysis_id"]) for r in res["records"])

    assert len(collected_ids) == 25
    assert set(collected_ids) == expected_ids

    # Re-run filtered query after changing page_size -> zero lost records
    high_res = store.query_records(risk_tier="HIGH", page=1, page_size=3)
    assert high_res["total_count"] == 8
    high_p2 = store.query_records(risk_tier="HIGH", page=2, page_size=3)
    high_p3 = store.query_records(risk_tier="HIGH", page=3, page_size=3)
    swept_high = [r["analysis_id"] for r in (*high_res["records"], *high_p2["records"], *high_p3["records"])]
    assert len(swept_high) == 8
    assert len(set(swept_high)) == 8
