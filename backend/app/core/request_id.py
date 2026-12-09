"""Request-scoped correlation ID: accept, sanitize, generate, propagate.

The middleware:
 1. Reads an incoming ``X-Request-ID`` header if present.
 2. Validates and sanitises it (max 64 chars, alphanumeric/-/_/. only).
    Invalid values are silently replaced with a fresh UUID so the request
    still gets a usable ID without exposing injection-friendly bytes in logs.
 3. If no header is present a UUID4 hex string is generated.
 4. The resolved ID is returned in the response as ``X-Request-ID``.
 5. All backend log records emitted *during the request* carry the
    ``request_id`` extra field via a thread-local logging filter.

Log injection notes
-------------------
Only characters in ``[A-Za-z0-9._-]`` pass through; anything else triggers
replacement so the ID can never carry newlines, control characters, or format
strings into the log stream.
"""

from __future__ import annotations

import logging
import re
import threading
import uuid

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_local = threading.local()


def _safe_request_id(raw: str | None) -> str:
    """Validate and return a safe request ID, generating a fresh UUID if invalid."""
    if raw:
        clean = (raw or "").strip()
        if _SAFE_ID_RE.match(clean):
            return clean
    return uuid.uuid4().hex


def current_request_id() -> str:
    """Return the request ID bound to this thread, or empty string outside a request."""
    return getattr(_local, "request_id", "")


class RequestIdFilter(logging.Filter):
    """Inject ``request_id`` into every LogRecord emitted on this thread."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current_request_id()
        return True


def add_request_id_filter(logger_name: str = "codechange") -> None:
    """Attach the filter to every handler of the named logger (and its root)."""
    _filter = RequestIdFilter()
    for name in (logger_name, ""):
        log = logging.getLogger(name)
        for handler in log.handlers:
            handler.addFilter(_filter)


def request_id_middleware(app):  # noqa: ANN001, ANN201
    """ASGI middleware factory (wraps any ASGI app)."""
    async def _middleware(scope, receive, send):  # noqa: ANN001, ANN201
        if scope["type"] != "http":
            await app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw_id = headers.get(b"x-request-id", b"").decode("ascii", errors="replace")
        req_id = _safe_request_id(raw_id or None)
        _local.request_id = req_id

        async def send_with_header(message):  # noqa: ANN001, ANN201
            if message["type"] == "http.response.start":
                existing = list(message.get("headers", []))
                existing.append((b"x-request-id", req_id.encode("ascii")))
                message = {**message, "headers": existing}
            await send(message)

        try:
            await app(scope, receive, send_with_header)
        finally:
            _local.request_id = ""

    return _middleware
