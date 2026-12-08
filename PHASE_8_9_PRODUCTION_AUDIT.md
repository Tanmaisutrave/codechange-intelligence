# PHASE 8.9 — PRODUCTION READINESS AUDIT

**Project:** CODECHANGE INTELLIGENCE — *Predict. Explain. Prevent.*  
**Audit Date:** 2026-12-08  
**Scope:** Full-stack inspection of `backend/` (FastAPI, ML inference, SHAP explainability, persistence, datasets, tests) and `frontend/` (React, TypeScript, Vite, service layer, UI pages, static data modules).

---

## 1. Current System Inventory Summary

- **Backend:** Python 3.12 + FastAPI `0.165.2`, Pydantic `2.14.4`, `pydantic-settings 2.16.4`, `scikit-learn 1.9.1`, `xgboost 3.4.1`, `shap 0.54.1`, `joblib 1.6.0`, `uvicorn 0.55.0`.
  - Routers registered in `backend/app/main.py`: `health`, `status`, `repositories`, `prediction`, `explanations`.
  - ML inference reuses Phase 8.5 point-in-time feature extraction (`ml/features/inference_builder.py`), frozen Phase 8.6 `random_forest` pipeline (`artifacts/models/selected_model_pipeline.joblib`), and Phase 8.7 `TreeExplainer` SHAP wrapper (`app/services/explanation_service.py`).
  - Prediction history persists to `backend/storage/analysis_history.jsonl` via `AnalysisHistoryStore`.
- **Frontend:** React `19.3.1`, TypeScript `~7.0.2`, Vite `^8.4.0`, Tailwind CSS `^4.3.5`, React Router `^7.18.7`, Framer Motion `^15.0.1`, Lucide Icons, `oxlint`.
  - API service layer in `frontend/src/services/*.ts` reading `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`).
  - Core pages connected to backend APIs: `AppOverviewPage`, `RepositoriesPage`, `CommitIntelligencePage`, `FileRiskExplorerPage`, `ModelInsightsPage`, `AnalysisHistoryPage`, `SettingsPage`.
- **Infrastructure & Deployment Assets:** Currently **none** (no root `.gitignore`, no `.dockerignore`, no `Dockerfile` for backend/frontend, no `docker-compose.yml`, no reverse-proxy SPA fallback config).

---

## 2. Prioritized Production Blockers & Remediation Matrix

### HIGH Severity (Security & Readiness Blockers)

1. **Path Traversal Vulnerability via `repo_id` (`CWE-22`)**
   - **Where:** `backend/app/services/repository_index_service.py` (`get_indexed_repository`, `list_repository_commits`), `backend/app/services/prediction_service.py` (`_resolve_commit_record`, `_compute_features_for_commit`), `backend/app/services/explanation_service.py` (`get_commit_explanation`).
   - **Risk:** `repo_id` is stripped and interpolated directly into `settings.raw_data_dir / clean_id` and `settings.processed_data_dir / repo_id` without character allowlist validation or canonical path confinement (`resolve().is_relative_to(...)`). Strings containing `..`, `/` or `\` could probe directories outside `data/`.
   - **Remediation:** Enforce a strict `validate_repo_id()` helper (`^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`, rejecting `..`, `/`, `\`) plus canonical `Path.resolve().is_relative_to(base.resolve())` checks across all services and schemas.

2. **Git Argument Injection & SSRF Risk in Git Acquisition Utilities (`CWE-88`, `CWE-918`)**
   - **Where:** `backend/ml/datasets/git_extractor.py` (`clone_or_update_repository`, `extract_commits`, `get_repository_head_sha`), `backend/ml/features/inference_builder.py` (`extract_single_commit_record`).
   - **Risk:** `clone_or_update_repository(repo_url, ...)` passes unvalidated `repo_url` to `git clone`, creating SSRF/local-file-read vectors (`file://`, `ext::`, private IPs) and option injection if values begin with `-`. Subprocess Git invocations lack explicit `timeout=` limits and `--` / ref validation.
   - **Remediation:** Add `validate_git_remote_url()` (HTTPS-only allowlist excluding localhost/link-local/private IPs and `-` prefixes), validate `ref`/`branch`/`commit_sha` against `-` flag prefixes, enforce `subprocess.run(..., timeout=...)`, and pass `--` separators where appropriate.

3. **Incomplete Readiness Verification (`health` vs `ready`)**
   - **Where:** `backend/app/api/health.py`.
   - **Risk:** `GET /health` hardcodes `model_loaded=False` (required by legacy `tests/test_api.py`), while `GET /api/v1/health` only checks `(settings.artifacts_dir / "models" / "selected_model_pipeline.joblib").exists()`. It does **not** verify whether `model_metadata.json`, `feature_columns.json`, `model_comparison.json`, or writable `storage_dir` are available, nor whether the model bundle actually deserializes cleanly, and never returns HTTP `503` when readiness prerequisites fail.
   - **Remediation:** Preserve `/health` backwards compatibility (`status="ok"`, `model_loaded=False`) for Phase 8.2 tests; add `GET /ready` and `GET /api/v1/ready` plus richer diagnostics on `GET /api/v1/health` distinguishing `app_alive`, `model_artifacts_available`, `model_loaded`, and `storage_available`, returning HTTP `503` on `/ready` when unready.

4. **Missing Production Containerization & Ignore Controls**
   - **Where:** Project root (`d:\ML\ML Project-01`).
   - **Risk:** No root `.gitignore`, no `.dockerignore`, no `Dockerfile`, no `docker-compose.yml`, and no NGINX SPA history fallback configuration exist. Containerizing naively would pull `.venv/`, `.env` secrets (`GITHUB_TOKEN`), `node_modules/`, and large `backend/data/raw/` clones into build contexts.
   - **Remediation:** Add root `.gitignore`, backend/frontend `.dockerignore`, multi-stage backend & frontend Dockerfiles (including SPA `try_files` fallback and security headers), non-root container users, `docker-compose.yml`, and deployment documentation.

---

### MEDIUM Severity (Reliability, Performance, Data Integrity & Residual Demo Surfaces)

5. **CORS, Request Limits, and Unauthenticated Public Exposure**
   - **Where:** `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/core/exceptions.py`.
   - **Risk:** `CORSMiddleware` currently specifies `allow_headers=["*"]`; `app.py` has no request size cap middleware or diagnostic request-ID/structured logging; all endpoints (`/api/v1/predict`, `/api/v1/analyze`, `/api/v1/explanations/{sha}`, `/api/v1/history`, `/api/v1/repositories`, `/api/v1/metrics`) are unauthenticated.
   - **Remediation:** Restrict `allow_headers` explicitly (`Content-Type`, `Accept`, `Authorization`), validate configured `cors_origins`, enforce request body byte limits (`413 Payload Too Large`), add structured latency/diagnostic logging (never logging tokens/secrets), and clearly document gateway/auth requirements before public internet exposure.

6. **History Persistence Locking & Malformed-Line Resilience**
   - **Where:** `backend/storage/history_store.py`.
   - **Risk:** `append_record()` acquires `_WRITE_LOCK`, while `list_records()` reads unlocked and fails on any corrupted/partial JSONL line. Furthermore, local JSONL files are unsafe under multi-worker ASGI (`--workers > 1`) or multi-replica scaling.
   - **Remediation:** Synchronize reads and writes under a lock (and thread-safe file locking where supported), wrap `append_record()` error handling cleanly, skip malformed lines safely with warning logs, and document single-instance JSONL limitation + PostgreSQL/SQLite recommendation in deployment docs.

7. **Linear Commit Lookup & Repeated Disk I/O in Inference/Metrics**
   - **Where:** `backend/app/services/prediction_service.py`, `backend/app/services/repository_index_service.py`, `backend/app/services/metrics_service.py`, `backend/app/services/explanation_service.py`.
   - **Risk:**
     - `_resolve_commit_record()` iterates linearly over 8,192 `commits_history` entries per request (`O(N)`).
     - `metrics_service.get_model_metrics_overview()` re-reads 5 JSON files from disk on every call.
     - No startup lifespan warmup for the ML pipeline (`_get_prediction_bundle`), meaning cold latency on the first `/predict` or `/analyze` call.
     - `AnalysisHistoryStore` / prediction endpoints need concurrency safety when caching loaded bundles (`threading.RLock`).
   - **Remediation:** Add cached $O(1)$ SHA dictionary lookup for commits, cache `get_model_metrics_overview()` keyed by artifact paths/mtime, add FastAPI `lifespan` warmup (best-effort non-fatal if artifacts missing), and bound history/commit responses via strict query limits.

8. **Leftover Demo References & Stale Prototype Copy in Frontend**
   - **Where:** `frontend/src/pages/app/SettingsPage.tsx`, `frontend/src/components/app/AppSidebar.tsx`, `frontend/src/components/common/PreviewModal.tsx`, `frontend/src/pages/app/DependencyGraphPage.tsx`, `frontend/src/components/app/NotificationPopover.tsx`.
   - **Risk:** `SettingsPage.tsx` uses `DEMO_REPOSITORIES` for its dropdown instead of `backendRepositories`, states `"About This Demo Prototype"`, and falsely claims *"All risk scores, confusion matrices, ROC/PR curves, and SHAP waterfall values are illustrative UI examples"* even though `ModelInsightsPage` and `CommitIntelligencePage` now run live ML/SHAP inference. `AppSidebar.tsx` still displays `"Demo Workspace"`.
   - **Remediation:** Connect `SettingsPage.tsx` active repository selector and copy cleanly to live `backendRepositories` / workspace status while keeping demo-only alerts/preferences accurately labeled (`Local Simulation Only` / `DEMO DATA`), update `AppSidebar.tsx` workspace badge to reflect live mode accurately, and keep `DependencyGraphPage.tsx` and `NotificationPopover.tsx` clearly flagged as `DEMO DATA`.

9. **Frontend URL Config Validation & Link Hygiene**
   - **Where:** `frontend/src/services/apiClient.ts`, `frontend/src/pages/app/CommitIntelligencePage.tsx`, `frontend/src/pages/app/RepositoriesPage.tsx`.
   - **Risk:** `getApiBaseUrl()` accepts arbitrary strings in `VITE_API_BASE_URL` without validating HTTP(S) scheme. `AnalyzeResponse.explanation_endpoint` is generated backend-side; frontend uses fixed React Router `<Link>` routes (`/app/model-insights?commit=...`) and `encodeURIComponent()` should guard all query parameters constructed dynamically in frontend service requests.
   - **Remediation:** Validate `VITE_API_BASE_URL` uses `http:` or `https:` protocol in `apiClient.ts`, URL-encode all query/path inputs (`encodeURIComponent`), verify zero `dangerouslySetInnerHTML` usage (`0` found), and inspect link targets.

---

### LOW Severity (Observability & Verification Gaps)

10. **Host Environment Verification Constraints**
    - Chrome DevTools remote debugging was unavailable during Phase 8.8 (`DevToolsActivePort ENOENT`), and `docker` CLI is not installed on this Windows host.
    - **Remediation:** Re-attempt browser automation in Step 4; if host Chrome CDP remains unavailable, record the exact error transparently and deliver a complete manual QA checklist alongside live HTTP/build verification. Write syntactically validated Docker configs and inspect them carefully, while honestly reporting Docker CLI unavailability so `docker build` is not falsely claimed as executed.

11. **Backwards-Compatibility Guard on Legacy Endpoints (`status.py`)**
    - `GET /health` and `GET /api/v1/status` have explicit Phase 8.2 unit tests in `backend/tests/test_api.py` checking exact legacy fields (`model_loaded is False`, `status == "phase_8_2_data_pipeline"`).
    - **Remediation:** Preserve those two endpoints untouched to avoid breaking/weakening existing tests; place production readiness checks on `GET /ready`, `GET /api/v1/ready`, and `GET /api/v1/health`.

---

## 3. Dependency & Hygiene Snapshot

- **Secrets:** `backend/.env` is ignored by `backend/.gitignore` and never imported by `frontend/`. No `VITE_` secret variables exist (`frontend/.env.example` holds only `VITE_API_BASE_URL`).
- **Frontend `dangerouslySetInnerHTML` Scan:** None present in `frontend/src/`.
- **Legacy Static Demo Files (`frontend/src/data/`):** Still needed only by marketing showcase (`marketingData.ts`), shared type/color constants (`dashboardData.ts`, `appShellData.ts`), simulated dependency topology (`dependencyData.ts`), and bell notification feed (`DEMO_NOTIFICATIONS`). Static unused mock arrays (`commitData.ts`, `fileRiskData.ts`, `analysisHistoryData.ts`) are no longer imported by any workspace page.
