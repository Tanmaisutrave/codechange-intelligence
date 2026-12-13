# PHASE 8.14 — GitHub OAuth Removal & Direct Access Restoration Report

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Date:** 2026-12-13  
**Objective:** Remove GitHub OAuth authentication introduced in Phase 8.14 Stage 4 and restore direct access to the application dashboard without login, while preserving all Stage 1–3 security/reliability improvements, Stage 4 CI and progress-stage enhancements, production ML artifacts, and datasets.

---

## 1. Files Removed (`8` files)

- `backend/app/api/auth.py` — Removed `/api/v1/auth/github/login`, `/callback`, `/me`, and `/logout` OAuth endpoints.
- `backend/app/core/auth_sessions.py` — Removed `SQLiteSessionStore` (`auth_sessions` SQLite session table manager used exclusively for GitHub OAuth).
- `backend/tests/test_github_oauth.py` — Removed OAuth-only backend unit/integration tests.
- `frontend/src/components/app/ProtectedRoute.tsx` — Removed route auth guard blocking `/app`.
- `frontend/src/components/app/__tests__/protectedRoute.test.tsx` — Removed `ProtectedRoute` test suite.
- `frontend/src/contexts/AuthContext.tsx` — Removed OAuth session React context/provider (`frontend/src/contexts` directory also removed).
- `frontend/src/pages/LoginPage.tsx` — Removed `/login` GitHub sign-in page.
- `frontend/src/services/authService.ts` — Removed `fetchCurrentUser`, `logoutGitHub`, and `startGitHubLogin` API client helpers.

*(Note: No OAuth-only Python or npm dependencies were listed in `backend/requirements.txt` or `frontend/package.json`; `httpx` and `pydantic-settings` remain required by GitHub data acquisition scripts and application configuration.)*

---

## 2. Files Modified & Added

### Modified (`9` files)
- [backend/app/main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py): Unregistered `auth_router` and restored `CORSMiddleware(..., allow_credentials=False)` while preserving `X-API-Key` header allowance, Stage 3 request-ID logging middleware, security headers, and body size enforcement.
- [backend/app/core/config.py](file:///d:/ML/ML%20Project-01/backend/app/core/config.py): Removed `github_oauth_client_id`, `github_oauth_client_secret`, `github_oauth_callback_url`, `frontend_url`, `auth_session_ttl_seconds`, `auth_session_cookie_name`, `auth_state_cookie_name`, and `auth_cookie_secure`; preserved `api_key`, `rate_limit_per_minute`, `onboarding_rate_limit_per_minute`, `clone_depth`, `github_token`, and cloning/security settings.
- [backend/.env.example](file:///d:/ML/ML%20Project-01/backend/.env.example): Removed `# GitHub OAuth ...` commented configuration variables while keeping `API_KEY`, `RATE_LIMIT_PER_MINUTE`, `ONBOARDING_RATE_LIMIT_PER_MINUTE`, `CLONE_DEPTH`, and `GITHUB_TOKEN`.
- [docker-compose.yml](file:///d:/ML/ML%20Project-01/docker-compose.yml): Removed `GITHUB_OAUTH_*`, `FRONTEND_URL`, and `AUTH_*` environment entries while keeping `API_KEY`, rate-limit vars, writable `/app/data`, read-only baseline submounts, and healthchecks.
- [frontend/src/App.tsx](file:///d:/ML/ML%20Project-01/frontend/src/App.tsx): Removed `AuthProvider`, `ProtectedRoute`, `LoginPage`, and `/login` route so `/` renders `<LandingPage />` and `/app/*` routes render `<AppLayout />` directly without any sign-in barrier.
- [frontend/src/components/app/UserMenu.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/UserMenu.tsx): Removed `useAuth` / OAuth `/me` user state and restored the direct workspace menu (`EL` / `Engineering Lead` / `demo-session · preview` / `Demo` link to `/`).
- [frontend/src/services/apiClient.ts](file:///d:/ML/ML%20Project-01/frontend/src/services/apiClient.ts): Removed `credentials: 'include'` while preserving `VITE_API_BASE_URL` validation, timeout handling, and optional `VITE_API_KEY` (`X-API-Key`) support.
- [backend/tests/test_api_protection.py](file:///d:/ML/ML%20Project-01/backend/tests/test_api_protection.py): Added `test_github_oauth_routes_removed_and_direct_access_preserved` alongside all existing Stage 2 `API_KEY` and sliding-window rate-limit tests.
- [README.md](file:///d:/ML/ML%20Project-01/README.md): Removed GitHub OAuth setup steps, SQLite session mentions, `/api/v1/auth/github/*` route listings, and OAuth environment variables; documented direct workspace access without login and `X-API-Key` + rate-limit protections.

### Added (`2` files)
- [directAccess.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/__tests__/directAccess.test.tsx): Verifies `/app` renders the workspace dashboard (`Software Risk Analytics`) directly without redirecting to `/login`, `/login` renders `NotFoundPage` (`404`), and `UserMenu` renders cleanly without `AuthProvider`.
- `PHASE_8_14_OAUTH_REMOVAL_REPORT.md`: This completion report.

---

## 3. Preserved Features & Production Integrity Verification

- **Security & Reliability Protections Preserved (Stage 1–4):**
  - Optional static `API_KEY` (`X-API-Key` header enforcement in [api_protection.py](file:///d:/ML/ML%20Project-01/backend/app/core/api_protection.py)) and per-client sliding-window rate limiting (`RATE_LIMIT_PER_MINUTE`, `ONBOARDING_RATE_LIMIT_PER_MINUTE`).
  - Stage 3 experimental pipeline SHA-256 cache ([test_stage3_caching.py](file:///d:/ML/ML%20Project-01/backend/tests/test_stage3_caching.py)), bounded JSONL pagination ([test_stage3_history.py](file:///d:/ML/ML%20Project-01/backend/tests/test_stage3_history.py)), `X-Request-ID` middleware ([test_stage3_request_id.py](file:///d:/ML/ML%20Project-01/backend/tests/test_stage3_request_id.py)), and hardened Docker / NGINX deployment config ([test_deployment_config.py](file:///d:/ML/ML%20Project-01/backend/tests/test_deployment_config.py)).
  - Stage 4 repository analysis `progress_stage` stepper UI in [RepositoriesPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/RepositoriesPage.tsx) and GitHub Actions workflow in [.github/workflows/ci.yml](file:///d:/ML/ML%20Project-01/.github/workflows/ci.yml).
- **Production ML & Baseline Integrity:**
  - Verified all **7 baseline SHA-256 checkpoints** via `ml.datasets.provenance.compute_sha256` against [baseline_integrity_verification.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/reports/baseline_integrity_verification.json): `BASELINE_SHA_MISMATCHES: []`, `COUNT: 7`.
  - Production Random Forest (`baseline_v1_68`, threshold `0.70`, `68` base features, uncalibrated), experimental multi-language models (`auto_promote_experimental = false`), indexed repositories, and prediction history were not altered.
  - Zero tracked `.env` or secret files (`backend/.env` and `frontend/.env` remain untracked).

---

## 4. Verification & Test Results

- **Backend Full Pytest Suite (`.\.venv\Scripts\python.exe -m pytest -v`):**
  - **Result:** **`114 passed, 0 failed`** (`5` third-party/deprecation warnings, `169.55s`), including all `6` tests in [test_api_protection.py](file:///d:/ML/ML%20Project-01/backend/tests/test_api_protection.py) (API-key auth, rate limiting, and `test_github_oauth_routes_removed_and_direct_access_preserved`).
- **Frontend Test Suite (`pnpm test --run`):**
  - **Result:** **`5 test files passed (5)`, `13 tests passed (13)`** (`5.10s`), including [directAccess.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/__tests__/directAccess.test.tsx) confirming `/app` loads the dashboard (`Software Risk Analytics`) directly without a `/login` redirect, `/login` returns 404, and `UserMenu` functions without `AuthProvider`.
- **Frontend Lint (`pnpm run lint`):**
  - **Result:** **`0 warnings and 0 errors`** (`oxlint`, `115` files, `64ms`).
- **Frontend Production Build (`pnpm run build` -> `tsc -b && vite build`):**
  - **Result:** Exited `0` (`built in 5.08s`).
- **Live Application Startup & Public GitHub Onboarding Smoke Test (`uvicorn app.main:app`):**
  - Executed against live FastAPI application with real `artifacts/` and isolated temporary `DATA_DIR` / `STORAGE_DIR` (`API_KEY` unset, zero OAuth session):
    - `GET /ready`: HTTP `200` (`startup_ready: true`)
    - `GET /api/v1/health`: `"ok"`, `GET /api/v1/status`: `"operational"`, `ml_model_status: "loaded"`
    - `GET /api/v1/auth/github/login`: HTTP `404`
    - `POST /api/v1/repositories` (`https://github.com/octocat/Hello-World`): HTTP `202` -> polled to `indexing_status: "ready"` (`commits_count: 3`) -> `POST /api/v1/predict` returned `predicted_risk_probability: 0.12906319` (`200`).

---

## 5. Remaining Manual Steps

1. If you previously populated `GITHUB_OAUTH_*` / `AUTH_*` values inside local untracked `backend/.env`, you can remove those unused lines from your local `backend/.env` file.
2. If you ran the previous OAuth build locally and want to clean up old runtime session state, you may optionally delete `backend/storage/auth_sessions.sqlite3` if present on disk.
