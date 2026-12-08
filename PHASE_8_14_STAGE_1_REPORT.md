# PHASE 8.14 — Stage 1 Report: Container & Startup Deployment Blocker Fixes

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*
**Date:** 2026-12-08
**Scope:** C1, C2, C3, C4 from [PHASE_8_14_FINAL_AUDIT.md](PHASE_8_14_FINAL_AUDIT.md) only. No production model, dataset, threshold, calibration, or experimental-isolation changes.

---

## 1. Production Integrity Verification (Post-Change)

All seven baseline SHA-256 checkpoints were **recalculated on disk after the fixes — 7/7 MATCH**, byte-identical to the Phase 8.13 verification:

| Baseline File | SHA-256 | Match |
|---|---|---|
| `artifacts/models/feature_columns.json` | `ba5f5f44…e0167` | Yes |
| `artifacts/models/model_metadata.json` | `f3059da1…d86c` | Yes |
| `artifacts/models/selected_model_pipeline.joblib` | `5f44a94a…7964f` | Yes |
| `artifacts/explainability/global_feature_importance.json` | `155d680f…7dcc` | Yes |
| `data/raw/fastapi/commits.jsonl` | `93cf1b9f…96e3` | Yes |
| `data/processed/fastapi/commit_labels.jsonl` | `5b85442…c080` | Yes |
| `data/processed/fastapi/features/commit_features.jsonl` | `2388af7b…4f47` | Yes |

Preserved boundaries (verified by passing test suite):
- Production model `baseline_v1_68` (Random Forest, 68 base features / 83 preprocessed inputs, `selected_threshold: 0.70` in `model_metadata.json`) — untouched, never reloaded into training.
- `probability_calibrated = false` — asserted by `test_prediction_api.py` and `test_multi_language_inference.py`.
- `auto_promote_experimental = false`, `is_production_default = false` on every experimental model — asserted by `test_experimental_api.py`, `test_cross_repo_evaluation.py`, `test_cross_language_experiments.py`.
- Experimental artifacts remain under `backend/artifacts/experiments/` only.
- Original FastAPI baseline datasets untouched (checksums above).

---

## 2. Fixes Implemented

### C1 — `backend/Dockerfile` missing storage modules
- Replaced the two-file copy (`storage/__init__.py`, `storage/history_store.py`) with `COPY storage/ ./storage/`, so `storage.repository_registry` and `storage.experimental_registry` (imported unconditionally by the repositories and experimental routers in `app/main.py`) ship in the image. The existing `.dockerignore` already excludes `storage/*.jsonl`, so the local `analysis_history.jsonl` is not baked in.
- Writable directory creation extended to `/app/data/repositories` and `/app/data/evaluation`; all of `/app` and `/opt/ts-parser` chowned to `appuser` (UID 10001, non-root, unchanged).

### C2 — `docker-compose.yml` read-only data mount
- `./backend/data:/app/data` is now mounted **read-write** so onboarding can write clones, `commits.jsonl`, `commit_features.jsonl`, manifests, and `repositories/registry.json` under `/app/data/repositories/{id}/`.
- Baseline and evaluation datasets stay protected via nested read-only binds (nested mounts take precedence over the parent): `data/raw`, `data/processed`, `data/evaluation`, and `data/manifests` are `:ro`.
- `artifacts` remain `:ro`; prediction history persists in the named `backend_storage` volume.
- Compose file validated by YAML parse (backend volumes listed correctly, both services intact).

### C3 — TypeScript/JavaScript parser in Docker
Two-part fix:

1. **`backend/app/ml/language_parsers/ts_js_parser.py`** — the parse-ast module and Node runtime are now resolvable via explicit environment overrides with strict precedence:
   - `TS_PARSER_MODULE_PATH` → absolute path to `rolldown/dist/parse-ast-index.mjs`. If set but missing, the parser degrades **honestly** to `parser_unavailable` (no silent fallback that pretends to work), and the error detail names the variable to configure.
   - `TS_PARSER_NODE_EXECUTABLE` → explicit Node binary; a broken explicit path disables the runtime rather than falling through.
   - Fallback to the previous repository-local `frontend/node_modules/.pnpm/rolldown@*` discovery remains for local development.
2. **`backend/Dockerfile`** — the runtime stage now installs Node.js (pinned via `ARG NODE_VERSION=v26.14.0`, official `nodejs.org` tarball, `curl`/`xz-utils` installed then purged) and `npm install --prefix /opt/ts-parser rolldown@1.3.4` (pinned via `ARG ROLLDOWN_VERSION`, matching the frontend toolchain's rolldown 1.3.4, which satisfies its `node ^20.19.0 || >=22.12.0` engine constraint). A `test -f` build-time assertion guarantees `dist/parse-ast-index.mjs` exists, and the image sets `ENV TS_PARSER_MODULE_PATH=/opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs`.
- **Verified end-to-end on this machine** using the real rolldown 1.3.4 module through the new env-var path: `status: parsed`, `function_count: 1`, `conditional_count: 1`, `cyclomatic_complexity: 2` for a TypeScript sample — the same mechanism the container will use.
- `backend/.env.example` documents both overrides.

### C4 — Live `/api/v1/status`
- Removed the hardcoded `phase_8_2_data_pipeline` / `not_trained` values. `status.py` now calls `evaluate_readiness(settings)` (the same diagnostic powering `/ready`) and reports:
  - `status`: `operational` (all checks ready) or `degraded`.
  - `ml_model_status`: `loaded` / `artifacts_available_load_failed` / `not_trained`.
  - New live fields `model_loaded`, `model_artifacts_available`, `storage_available`.
- `StatusResponse` schema extended accordingly (backwards-compatible: previously hardcoded fields keep their names).
- Live verification: `/ready → ready model_loaded=True storage=True`, `/api/v1/health → ok model_loaded=True`, `/api/v1/status → operational ml_model_status=loaded model_loaded=True data_dirs_ready=True`.

---

## 3. Changed / Created Files

| File | Change |
|---|---|
| `backend/Dockerfile` | C1+C3: full `storage/` copy, Node + rolldown install, `TS_PARSER_MODULE_PATH` env, writable data dirs |
| `docker-compose.yml` | C2: RW data root + `:ro` baseline/evaluation/manifests submounts |
| `backend/app/ml/language_parsers/ts_js_parser.py` | C3: `TS_PARSER_MODULE_PATH` / `TS_PARSER_NODE_EXECUTABLE` env overrides, honest unavailability |
| `backend/app/api/status.py` | C4: rewritten to live readiness diagnostics |
| `backend/app/schemas/common.py` | C4: `StatusResponse` live fields + model-status semantics |
| `backend/.env.example` | C3: documented parser overrides |
| `backend/tests/test_api.py` | C4: live-model status test + degraded-path test |
| `backend/tests/test_cross_language_parsers.py` | C3: env-override resolution test (valid, missing, node-exe cases) |
| `backend/tests/test_deployment_config.py` | **New**: static regression guards for C1–C3 (Dockerfile storage copy, parser provisioning, compose mount layout) |
| `PHASE_8_14_STAGE_1_REPORT.md` | **New**: this report |

No frontend files were modified (Stage 1 is backend/deployment only); no ML code, datasets, or artifacts were touched.

---

## 4. Test Results

- **Backend: 74 passed, 5 warnings, 0 failures** (69 pre-existing + 5 new/updated; warnings are the known pre-existing deprecation/shap warnings from audit item M5, not regressions).
- New coverage: `test_status_endpoint_reports_live_model_state`, `test_status_endpoint_degraded_without_artifacts`, `test_ts_js_parser_env_overrides`, `test_dockerfile_copies_full_storage_package`, `test_dockerfile_provisions_js_ts_parser_runtime`, `test_compose_data_root_is_writable_with_readonly_baseline`.

Commands: `cd backend && .venv\Scripts\python -m pytest tests -q`

---

## 5. Docker Verification Status

**Not executable on this workstation** — no Docker CLI, Docker Desktop, podman, or usable WSL is installed (`docker` not found; WSL has no installed distribution). The following verification was therefore performed as the closest local equivalent, plus static configuration guards:

- Local uvicorn startup of `app.main:app` → `/ready`, `/api/v1/health`, `/api/v1/status` all green (Section 2, C4).
- Compose YAML parsed and mount precedence validated programmatically.
- Dockerfile/compose contents pinned by the new `test_deployment_config.py` regression tests.

**Commands required on a Docker-capable machine (run before closing Stage 1):**

```powershell
docker compose build --no-cache
docker compose up -d
# then verify:
curl http://localhost:8000/ready
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/status
# confirm storage modules import inside the image:
docker compose exec backend python -c "import storage.repository_registry, storage.experimental_registry, app.main; print('imports ok')"
# confirm JS/TS parser availability inside the container:
docker compose exec backend python -c "from app.ml.language_parsers.ts_js_parser import TypeScriptJavaScriptParser as P; p=P(); print('available:', p.is_available(), 'module:', p.parser_module)"
```

Expected: `/api/v1/status` → `{"status": "operational", "ml_model_status": "loaded", ...}`, parser `available: True` with module `/opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs`.

---

## 6. Residual Risks / Notes

1. **Node tarball URL** (`node-v26.14.0-linux-x64.tar.xz`) and `npm install rolldown@1.3.4` inside the image could not be executed locally; both are pinned via build args and the build-time `test -f` assertion will fail the build loudly if the layout ever changes.
2. Windows-host bind mounts of nested `:ro` subdirectories behave correctly under Docker Desktop, but should be sanity-checked during the first real `docker compose up`.
3. `data/manifests` is mounted `:ro`; onboarding writes its manifests under `data/repositories/{id}/manifests/`, which is writable. If a future script needs to write top-level manifests at runtime, that mount must be revisited.

**Stage 1 is functionally complete pending the Docker build/startup run on a Docker-capable host. Stage 2 (security, cloning & NGINX hardening) has NOT been started — awaiting approval.**
