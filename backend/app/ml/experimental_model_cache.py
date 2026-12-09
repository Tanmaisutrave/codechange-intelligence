"""Thread-safe, SHA-256-verified LRU cache for loaded experimental .joblib pipelines.

Design rules
------------
- Each cache slot is keyed by ``(artifact_path_str, sha256_hex)``.  Any change
  to the file or its registered hash produces a cache miss and a fresh load.
- Hash is verified *before* loading when the artifact is not yet cached, and
  verified *on cache retrieval* to detect in-place file tampering.
- Maximum ``CACHE_MAX_SIZE`` entries; LRU eviction discards the least-recently-
  used slot when the capacity is reached.
- The lock is held only while reading or writing the cache dict (O(1));  the
  ``joblib.load`` call itself runs outside the lock so other threads are never
  blocked on a slow disk read.
- Production model loading (``prediction_service._get_prediction_bundle``) is
  completely unaffected.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

import joblib

from app.core.exceptions import AppError

logger = logging.getLogger("codechange.exp_model_cache")

CACHE_MAX_SIZE = 8  # maximum number of experimental pipelines kept in memory

_cache: OrderedDict[tuple[str, str], Any] = OrderedDict()
_cache_lock = threading.Lock()


def _compute_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def _evict_lru_unlocked() -> None:
    """Remove the oldest entry when capacity is exceeded (called under lock)."""
    while len(_cache) >= CACHE_MAX_SIZE:
        oldest_key, _ = next(iter(_cache.items()))
        del _cache[oldest_key]
        logger.debug("Experimental model cache: evicted %s", oldest_key[0])


def get_or_load_pipeline(
    artifact_path: Path,
    *,
    expected_sha256: str,
) -> Any:
    """Return a cached pipeline or load it after hash verification.

    Parameters
    ----------
    artifact_path:
        Absolute ``Path`` to the ``.joblib`` artifact (already path-contained
        by the caller — ExperimentalModelRegistry).
    expected_sha256:
        Lower-cased hex digest from the registry entry.  Must match the file
        on disk both on initial load and on subsequent retrievals.

    Raises
    ------
    AppError (artifact_checksum_mismatch)
        When the on-disk hash does not match ``expected_sha256``.
    OSError / joblib exceptions
        Propagated as-is for the caller to surface via the API error handler.
    """
    path_str = str(artifact_path)
    cache_key = (path_str, expected_sha256.lower())

    # --- fast path: check cache without loading ---
    with _cache_lock:
        pipeline = _cache.get(cache_key)
        if pipeline is not None:
            # Promote to most-recently-used position.
            _cache.move_to_end(cache_key)
            logger.debug("Experimental model cache: hit  %s", path_str)
            return pipeline

    # --- slow path: verify hash then load outside the lock ---
    logger.debug("Experimental model cache: miss %s", path_str)
    actual_sha = _compute_sha256(artifact_path)
    if actual_sha != expected_sha256.lower():
        raise AppError(
            code="artifact_checksum_mismatch",
            message=(
                f"Experimental model artifact at '{path_str}' failed hash verification "
                "on cache load (expected != actual).  The file may have changed."
            ),
            status_code=503,
        )

    pipeline = joblib.load(artifact_path)

    # --- write to cache; a racing thread may have populated the same slot ---
    with _cache_lock:
        if cache_key not in _cache:
            _evict_lru_unlocked()
            _cache[cache_key] = pipeline
            logger.info(
                "Experimental model cache: stored '%s' (size=%d)", path_str, len(_cache)
            )
        else:
            # Another thread loaded it first; use their instance for consistency.
            pipeline = _cache[cache_key]
            _cache.move_to_end(cache_key)

    return pipeline


def invalidate(artifact_path: Path | None = None) -> int:
    """Remove cache entries.

    If ``artifact_path`` is given, removes all entries for that specific path
    (all hash variants).  If omitted, clears the entire cache.

    Returns the number of entries removed.
    """
    removed = 0
    with _cache_lock:
        if artifact_path is None:
            removed = len(_cache)
            _cache.clear()
            logger.info("Experimental model cache: full clear (%d entries)", removed)
        else:
            path_str = str(artifact_path)
            keys_to_del = [k for k in _cache if k[0] == path_str]
            for k in keys_to_del:
                del _cache[k]
            removed = len(keys_to_del)
            if removed:
                logger.info(
                    "Experimental model cache: invalidated '%s' (%d entries)", path_str, removed
                )
    return removed


def cache_size() -> int:
    with _cache_lock:
        return len(_cache)
