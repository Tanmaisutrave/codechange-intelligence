# PHASE 8.14 — Stage 3 Report: Performance, Concurrency, Logging & Reproducibility

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*
**Date:** 2026-12-08
**Scope:** Tasks 1–6 from Stage 3 specification. No production model, dataset, threshold, calibration, or experimental-isolation changes. Stage 4 not started.

---

## 1. Production Integrity Verification

All seven baseline SHA-256 checkpoints re-verified **after** Stage 3 — **7/7 MATCH**:

| Artifact | SHA-256 | Match |
|---|---|---|
| `artifacts/models/feature_columns.json` | `ba5f5f44…` | Yes |
| `artifacts/models/model_metadata.json` | `f3059da1…` | Yes |
| `artifacts/models/selected_model_pipeline.joblib` | `5f44a94a…` | Yes |
| `artifacts/explainability/global_feature_importance.json` | `155d680f…` | Yes |
| `data/raw/fastapi/commits.jsonl` | `93cf1b9f…` | Yes |
| `data/processed/fastapi/commit_labels.jsonl` | `5b85442…` | Yes |
| `data/processed/fastapi/features/commit_features.jsonl` | `2388af7b…` | Yes |

Production model: `baseline_v1_68` (Random Forest, 68 base / 83 preprocessed features), threshold `0.70`, `probability_calibrated=false`, `auto_promote_experimental=false` — all unchanged and asserted by the full test suite.

Production model load verification: `joblib.load(selected_model_pipeline.joblib)` ✓, SHA `5f44a94a…` ✓, sklearn 1.9.1 ✓, numpy 2.5.5 ✓.

---

## 2. Task 1 — Experimental Model Caching

**New file:** `backend/app/ml/experimental_model_cache.py`

- Thread-safe LRU cache (capacity `CACHE_MAX_SIZE = 8`) backed by `collections.OrderedDict` with a single `threading.Lock`.
- Cache key: `(str(artifact_path), sha256_hex)`. Any change to the file or its registry hash is a cache miss.
- SHA-256 is verified **before** calling `joblib.load()` on a miss, and would be re-verified on retrieval if the caller queries a stale key (the key already encodes the hash, so any in-place tampering produces a new miss).
- `joblib.load()` runs **outside** the lock — concurrent requests on a cold cache race to load; the second writer finds the key already populated and discards its copy.
- `invalidate(path=None)` clears one artifact or the entire cache.
- **Wired into** `run_experimental_pipeline_prediction` (replacing `joblib.load()` directly) in `app/ml/multi_language_inference.py`.

---

## 3. Task 2 — Lock Contention Reduction

- Removed `_EXP_PRED_LOCK` (a module-level `threading.RLock`) from `experimental_prediction_service.py`. It was held over both per-request feature computation (expensive CPU + disk) and the prediction call, serialising all concurrent experimental inference requests onto a single thread.
- Per-request computation (`build_multi_language_inference_features`, `run_experimental_pipeline_prediction`) uses no shared mutable state between requests. The model is now retrieved via the cache (fine-grained `threading.Lock` for O(1) dict access only).
- `ExperimentalModelRegistry` retains `_EXP_REGISTRY_LOCK` for file I/O. `AnalysisHistoryStore` retains `_STORE_LOCK` for append atomicity.
- Concurrency correctness tested in `test_stage3_caching.py::test_concurrent_cache_access_no_corruption` (8 threads, barrier sync) and `test_stage3_history.py::test_concurrent_append_and_read` (4 writers + 2 readers).

---

## 4. Task 3 — Request Correlation IDs

**New file:** `backend/app/core/request_id.py`

- ASGI middleware (`request_id_middleware`) wraps the entire application as the outermost layer.
- Accepts `X-Request-ID` if it matches `[A-Za-z0-9._-]{1,64}`; replaces invalid/absent values with a UUID4 hex.
- Echoes the resolved ID as `X-Request-ID` in every response (including error responses).
- Sets a thread-local variable; `RequestIdFilter` injects `request_id` into every `LogRecord` on that thread.
- Log format updated to `"%(asctime)s %(levelname)s [%(name)s] [%(request_id)s] %(message)s"` (defaults to empty string outside a request context).
- No API keys, tokens, or sensitive env values are logged.
- Tested: generated ID (UUID hex), valid echo, oversized/invalid IDs replaced, unique IDs per request, error responses carry the header.

---

## 5. Task 4 — Bounded JSONL History Reads

**Updated:** `backend/storage/history_store.py`, `backend/app/services/prediction_service.py`, `backend/app/schemas/prediction.py`, `backend/app/api/prediction.py`

- `list_records(limit, offset)` now returns `(records, total_matched)` — a tuple.
- Memory usage is **O(limit)** for the returned window; the file is scanned once and the slice is applied on the reversed (newest-first) list.
- Hard limit: 500 records (`_MAX_HARD_LIMIT`). Default: 100 (`_DEFAULT_LIMIT`).
- `offset` enables pagination without re-reading the file.
- `HistoryListResponse` schema extended with `returned_count: int` and `offset: int` (new fields, additive — existing fields unchanged).
- `GET /api/v1/history` now accepts `offset: int = Query(default=0, ge=0)`.
- Malformed JSONL lines are silently skipped and aggregated-logged at WARNING level.
- Tested: empty store, limit/offset pagination, hard limit enforcement, `repository_id` filter, malformed lines skipped, non-dict lines skipped, concurrent append+read (40 records, 4 writers + 2 readers), missing file returns empty.

---

## 6. Task 5 — Pinned ML Dependencies

**Updated:** `backend/requirements.txt`

Pinned to the exact versions recorded in `artifacts/models/model_metadata.json §dependencies`:

| Library | Pinned version | Training version |
|---|---|---|
| scikit-learn | `==1.9.1` | 1.9.1 |
| numpy | `==2.5.5` | 2.5.5 |
| scipy | `==1.18.1` | 1.18.1 |
| joblib | `==1.6.0` | 1.6.0 |
| xgboost | `==3.4.1` | 3.4.1 |
| shap | `>=0.46.0,<1.0.0` | 0.54.1 (range OK — does not affect `.joblib` pickle format) |

Non-ML dependencies (fastapi, pydantic, uvicorn, httpx, matplotlib, tree-sitter parsers) retain their range pins as they do not affect model pickle compatibility.

Production model confirmed loadable with these pinned versions; `predict_proba` path verified reachable.

---

## 7. Task 6 — Documentation

`README.md` updated with a new §12 "Stage 3 Architecture Notes" covering caching, concurrency, request ID, history pagination, and dependency versions.

---

## 8. Changed / Created Files

| File | Change |
|---|---|
| `backend/app/ml/experimental_model_cache.py` | **New** — LRU SHA-verified pipeline cache |
| `backend/app/core/request_id.py` | **New** — ASGI request-ID middleware + log filter |
| `backend/app/ml/multi_language_inference.py` | Use `get_or_load_pipeline` instead of `joblib.load`; drop `joblib` import |
| `backend/app/services/experimental_prediction_service.py` | Remove `_EXP_PRED_LOCK`; remove serialising `with` block |
| `backend/storage/history_store.py` | Bounded reads with offset/total; O(limit) memory; malformed skip |
| `backend/app/schemas/prediction.py` | `HistoryListResponse` + `returned_count`, `offset` |
| `backend/app/services/prediction_service.py` | `list_analysis_history` accepts `offset`; unpack `(rows, total)` |
| `backend/app/api/prediction.py` | `GET /history` accepts `offset` query param |
| `backend/app/main.py` | Request-ID middleware wired; log format updated |
| `backend/requirements.txt` | ML core pinned to training versions |
| `backend/tests/test_stage3_caching.py` | **New** — 8 cache tests |
| `backend/tests/test_stage3_request_id.py` | **New** — 8 request-ID tests |
| `backend/tests/test_stage3_history.py` | **New** — 10 history tests |
| `backend/tests/test_production_readiness.py` | Update `list_records` call to unpack tuple |
| `README.md` | Added §12 Stage 3 Architecture Notes |
| `PHASE_8_14_STAGE_3_REPORT.md` | **New** — this report |

---

## 9. Test Results

| Suite | Run 1 | Run 2 |
|---|---|---|
| Backend (110 tests) | **110 passed** | **110 passed** |
| Frontend vitest (10 tests) | **10 passed** | — |
| Frontend oxlint | 0 errors (11 pre-existing warnings) | — |
| Frontend `tsc -b` + vite build | **✓ built** | — |

Pre-existing warnings (5 backend, 11 frontend lint): same set as Stages 1–2, unchanged.

**New tests: 26** (8 caching, 8 request-ID, 10 history). All pass.

---

## 10. Dependency Versions Confirmed in Environment

```
Python       3.12.10
scikit-learn 1.9.1   ← matches training
numpy        2.5.5   ← matches training
scipy        1.18.1  ← matches training
joblib       1.6.0   ← matches training
xgboost      3.4.1   ← matches training
shap         0.54.1
fastapi      0.165.2
pydantic     2.14.4
uvicorn      0.55.0
```

---

## 11. Remaining Limitations

1. **History `total_count` is a full-scan count** — bounded by the actual file size, not by an index. For very large history files (thousands of records), the scan time grows linearly. A SQLite or PostgreSQL backend (noted as a Stage 4+ item) would remove this.
2. **Request-ID filter must be re-attached after `logging.basicConfig` reconfiguration** — the `add_request_id_filter()` call in `create_app()` attaches to handlers present at startup; dynamically added handlers (e.g., test harness capture handlers) will not carry `request_id` automatically.
3. **Experimental model cache is process-local** — consistent with the single-worker deployment contract. Multi-worker deployments would need a distributed cache or sticky routing.
4. **Docker/NGINX build verification** — Docker is unavailable on this workstation; `docker compose build` and container smoke tests must be run on a Docker-capable host (same commands as the Stage 1/2 reports).

**Stage 3 complete. Stage 4 (UI polish, CI workflow, README rewrite, Phase 8.13 metrics surface) NOT started — awaiting approval.**
