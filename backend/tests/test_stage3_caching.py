"""Phase 8.14 Stage 3: experimental model cache + lock contention tests."""

from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

import joblib
import numpy as np
import pytest

from app.ml.experimental_model_cache import (
    CACHE_MAX_SIZE,
    cache_size,
    get_or_load_pipeline,
    invalidate,
)
from app.ml.phase812_experiments import _build_sklearn_pipeline
from app.core.exceptions import AppError


@pytest.fixture(autouse=True)
def _clear_exp_cache():
    invalidate()
    yield
    invalidate()


def _make_pipeline(tmp_path: Path, name: str, n_features: int = 10) -> tuple[Path, str]:
    """Write a tiny trained pipeline to disk and return (path, sha256)."""
    pipe = _build_sklearn_pipeline(model_name="random_forest", scale_pos_weight=1.0)
    rng = np.random.default_rng(42)
    X = rng.normal(size=(20, n_features))
    y = np.array([i % 2 for i in range(20)])
    pipe.fit(X, y)
    path = tmp_path / f"{name}.joblib"
    joblib.dump(pipe, path)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return path, sha


def test_cache_miss_then_hit(tmp_path: Path) -> None:
    path, sha = _make_pipeline(tmp_path, "model_a")
    assert cache_size() == 0
    p1 = get_or_load_pipeline(path, expected_sha256=sha)
    assert cache_size() == 1
    p2 = get_or_load_pipeline(path, expected_sha256=sha)
    assert cache_size() == 1
    # Same object returned on cache hit
    assert p1 is p2


def test_cache_invalidation_forces_reload(tmp_path: Path) -> None:
    path, sha = _make_pipeline(tmp_path, "model_b")
    p1 = get_or_load_pipeline(path, expected_sha256=sha)
    removed = invalidate(path)
    assert removed == 1
    assert cache_size() == 0
    p2 = get_or_load_pipeline(path, expected_sha256=sha)
    # Fresh load after invalidation — may or may not be the same Python object
    assert p2 is not None


def test_tampered_artifact_rejected(tmp_path: Path) -> None:
    path, sha = _make_pipeline(tmp_path, "model_c")
    path.write_bytes(b"corrupted")
    with pytest.raises(AppError) as exc_info:
        get_or_load_pipeline(path, expected_sha256=sha)
    assert exc_info.value.code == "artifact_checksum_mismatch"
    assert cache_size() == 0


def test_wrong_expected_sha_rejected(tmp_path: Path) -> None:
    path, _sha = _make_pipeline(tmp_path, "model_d")
    with pytest.raises(AppError) as exc_info:
        get_or_load_pipeline(path, expected_sha256="0" * 64)
    assert exc_info.value.code == "artifact_checksum_mismatch"
    assert cache_size() == 0


def test_lru_eviction_at_capacity(tmp_path: Path) -> None:
    paths_and_shas = [_make_pipeline(tmp_path, f"ev_{i}") for i in range(CACHE_MAX_SIZE + 2)]
    for path, sha in paths_and_shas:
        get_or_load_pipeline(path, expected_sha256=sha)
    # Cache should not exceed the max size
    assert cache_size() <= CACHE_MAX_SIZE


def test_concurrent_cache_access_no_corruption(tmp_path: Path) -> None:
    """Multiple threads loading the same artifact must each get a valid pipeline."""
    path, sha = _make_pipeline(tmp_path, "concurrent_model")
    results: list[object] = []
    errors: list[Exception] = []
    barrier = threading.Barrier(8)

    def load():
        try:
            barrier.wait(timeout=5)
            pipeline = get_or_load_pipeline(path, expected_sha256=sha)
            results.append(pipeline)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=load) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)

    assert not errors, f"Errors during concurrent load: {errors}"
    assert len(results) == 8
    assert all(r is not None for r in results)
    # All threads must have received the same cached object after first load
    assert all(r is results[0] for r in results)


def test_full_cache_clear(tmp_path: Path) -> None:
    for i in range(3):
        path, sha = _make_pipeline(tmp_path, f"clear_{i}")
        get_or_load_pipeline(path, expected_sha256=sha)
    assert cache_size() == 3
    removed = invalidate()
    assert removed == 3
    assert cache_size() == 0
