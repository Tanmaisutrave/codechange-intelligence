"""Environment-configured API key authentication and per-client rate limiting.

Protection model:
- ``API_KEY`` (optional): when configured, expensive endpoints require the
  ``X-API-Key`` request header to match (constant-time comparison). When unset
  (local development default), authentication is disabled so existing
  frontend/API workflows keep working unchanged.
- ``RATE_LIMIT_PER_MINUTE`` / ``ONBOARDING_RATE_LIMIT_PER_MINUTE``: per-client
  sliding-window limits for inference and repository onboarding endpoints.
  Values <= 0 disable the respective limiter.

The limiter is process-local (single uvicorn worker per deployment contract) and
keyed by API-key fingerprint or client IP, so distinct API keys get distinct
budgets.
"""

from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections import deque

from fastapi import Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

API_KEY_HEADER = "X-API-Key"
_WINDOW_SECONDS = 60.0

ONBOARDING_SCOPE = "onboarding"
INFERENCE_SCOPE = "inference"


def _client_identifier(request: Request) -> str:
    """Identify the caller: API-key fingerprint when presented, else client IP."""
    key = request.headers.get(API_KEY_HEADER, "")
    if key:
        digest = hashlib.sha256(key.encode("utf-8", errors="replace")).hexdigest()[:16]
        return f"key:{digest}"
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return f"ip:{first}"
    real_ip = request.headers.get("X-Real-IP", "")
    if real_ip:
        return f"ip:{real_ip}"
    host = request.client.host if request.client else "unknown"
    return f"ip:{host}"


async def require_api_key(
    request: Request,  # noqa: ARG001 - reserved for future audit logging
    settings: Settings = Depends(get_settings),
) -> None:
    """Require a matching X-API-Key when API_KEY is configured; no-op otherwise."""
    expected = (settings.api_key or "").strip()
    if not expected:
        return
    provided = request.headers.get(API_KEY_HEADER, "")
    if not provided or not hmac.compare_digest(provided, expected):
        raise AppError(
            code="missing_or_invalid_api_key",
            message=(
                "A valid API key is required. Pass it via the "
                f"'{API_KEY_HEADER}' request header."
            ),
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class _SlidingWindowLimiter:
    """Thread-safe, process-local sliding-window rate limiter."""

    def __init__(self, limit: int, window_seconds: float = _WINDOW_SECONDS) -> None:
        self.limit = int(limit)
        self.window_seconds = float(window_seconds)
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> tuple[bool, float]:
        """Return (allowed, retry_after_seconds) for the given client key."""
        now = time.monotonic()
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            cutoff = now - self.window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1.0, self.window_seconds - (now - bucket[0]))
                return False, retry_after
            bucket.append(now)
            return True, 0.0


_LIMITERS: dict[tuple[str, int], _SlidingWindowLimiter] = {}
_LIMITERS_LOCK = threading.Lock()


def _get_limiter(scope: str, limit: int) -> _SlidingWindowLimiter:
    key = (scope, int(limit))
    with _LIMITERS_LOCK:
        limiter = _LIMITERS.get(key)
        if limiter is None:
            limiter = _SlidingWindowLimiter(limit)
            _LIMITERS[key] = limiter
        return limiter


def _scope_limit(scope: str, settings: Settings) -> int:
    if scope == ONBOARDING_SCOPE:
        return int(settings.onboarding_rate_limit_per_minute)
    return int(settings.rate_limit_per_minute)


def _rate_limit_response(retry_after: float) -> AppError:
    return AppError(
        code="rate_limit_exceeded",
        message=(
            "Too many requests. The per-minute limit for this endpoint group "
            "was exceeded; retry shortly."
        ),
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(max(1, int(round(retry_after))))},
    )


def enforce_rate_limit(scope: str):
    """Build a FastAPI dependency enforcing a per-client sliding-window limit."""

    async def dependency(
        request: Request, settings: Settings = Depends(get_settings)
    ) -> None:
        limit = _scope_limit(scope, settings)
        if limit <= 0:
            return
        limiter = _get_limiter(scope, limit)
        allowed, retry_after = limiter.allow(_client_identifier(request))
        if not allowed:
            raise _rate_limit_response(retry_after)

    return dependency
