"""Phase 8.14 Stage 3: X-Request-ID middleware tests."""

from __future__ import annotations

import logging
import re
import uuid

from fastapi.testclient import TestClient

from app.core.request_id import _safe_request_id, current_request_id, RequestIdFilter
from app.main import create_app
from app.core.request_id import request_id_middleware


def _make_client() -> TestClient:
    app = create_app()
    wrapped = request_id_middleware(app)
    return TestClient(wrapped)


UUID_HEX_RE = re.compile(r"^[0-9a-f]{32}$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def test_app_startup_does_not_raise() -> None:
    """Regression: logging configuration in create_app() must not raise ValueError."""
    # Import and call twice to also test the 'already configured' branch.
    app1 = create_app()
    app2 = create_app()
    assert app1 is not None
    assert app2 is not None


def test_logging_format_includes_request_id_field() -> None:
    """The root handler's formatter must carry %(request_id)s and use defaults."""
    root = logging.getLogger()
    # After create_app, at least one handler must have a formatter with request_id.
    create_app()
    has_request_id = any(
        h.formatter is not None and "request_id" in (h.formatter._fmt or "")
        for h in root.handlers
    )
    assert has_request_id, "No root handler formatter includes %(request_id)s"


def test_request_id_filter_injects_field() -> None:
    """RequestIdFilter must inject request_id onto LogRecord without altering message."""
    _filter = RequestIdFilter()
    record = logging.LogRecord("test", logging.INFO, "", 0, "msg", (), None)
    # Outside a request context the field should be the empty string.
    assert _filter.filter(record) is True
    assert record.request_id == ""


def test_generated_id_returned_when_no_header():
    client = _make_client()
    r = client.get("/health")
    assert r.status_code == 200
    rid = r.headers.get("x-request-id", "")
    assert UUID_HEX_RE.match(rid), f"Expected UUID hex, got: {rid!r}"


def test_valid_incoming_id_echoed_back():
    client = _make_client()
    given = "my-trace-id-abc-123"
    r = client.get("/health", headers={"X-Request-ID": given})
    assert r.headers.get("x-request-id") == given


def test_max_length_valid_id_echoed():
    client = _make_client()
    given = "a" * 64
    r = client.get("/health", headers={"X-Request-ID": given})
    assert r.headers.get("x-request-id") == given


def test_invalid_id_replaced_with_uuid():
    client = _make_client()
    for bad in ["id with spaces", "id\ninjection", "a" * 65, "id<script>", ""]:
        r = client.get("/health", headers={"X-Request-ID": bad})
        rid = r.headers.get("x-request-id", "")
        assert SAFE_ID_RE.match(rid), f"Unsafe ID in response for input {bad!r}: {rid!r}"
        # Should not echo the bad input literally
        if bad:
            assert rid != bad, f"Bad ID was echoed verbatim: {bad!r}"


def test_each_request_gets_unique_id():
    client = _make_client()
    ids = {client.get("/health").headers.get("x-request-id") for _ in range(5)}
    # All five should be distinct auto-generated UUIDs
    assert len(ids) == 5


def test_error_response_carries_request_id():
    client = _make_client()
    r = client.get("/api/v1/repositories/nonexistent-99999")
    assert r.status_code in {400, 404}
    assert "x-request-id" in r.headers


def test_safe_request_id_validation():
    # Valid inputs pass through unchanged
    assert _safe_request_id("abc-123") == "abc-123"
    assert _safe_request_id("trace.id_v2") == "trace.id_v2"
    assert _safe_request_id("A" * 64) == "A" * 64
    # Invalid inputs produce a UUID hex
    for bad in [None, "", "has space", "new\nline", "X" * 65, "emoji🚀"]:
        result = _safe_request_id(bad)
        assert UUID_HEX_RE.match(result), f"Expected UUID for {bad!r}, got {result!r}"
