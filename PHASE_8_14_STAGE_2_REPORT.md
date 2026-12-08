# PHASE 8.14 — Stage 2 Report: Security, Git Cloning & NGINX Hardening

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*
**Date:** 2026-12-08
**Scope:** H1 (API protection), H3 (NGINX security headers), H4 (git clone hardening) from [PHASE_8_14_FINAL_AUDIT.md](PHASE_8_14_FINAL_AUDIT.md). No production model, dataset, threshold, calibration, or experimental-isolation changes. Stages 3–4 not started.

---

## 1. Production Integrity Verification (Post-Change)

All seven baseline SHA-256 checkpoints **recalculated after Stage 2 — 7/7 MATCH**, byte-identical:

| Baseline File | Digest (prefix) | Match |
|---|---|---|
| `artifacts/models/feature_columns.json` | `ba5f5f44…` | Yes |
| `artifacts/models/model_metadata.json` | `f3059da1…` | Yes |
| `artifacts/models/selected_model_pipeline.joblib` | `5f44a94a…` | Yes |
| `artifacts/explainability/global_feature_importance.json` | `155d680f…` | Yes |
| `data/raw/fastapi/commits.jsonl` | `93cf1b9f…` | Yes |
| `data/processed/fastapi/commit_labels.jsonl` | `5b85442…` | Yes |
| `data/processed/fastapi/features/commit_features.jsonl` | `2388af7b…` | Yes |

Boundaries preserved and re-verified by the passing suite: `baseline_v1_68` (68/83 schema), threshold `0.70`, `probability_calibrated=false`, `auto_promote_experimental=false`, all experimental models `is_production_default=false`, FastAPI baseline datasets untouched. Secret scan of the full diff: **zero token patterns**; `backend/.env` remains untracked and unchanged.

---

## 2. H1 — API Key Authentication & Rate Limiting

### Design decisions
- **Authentication is opt-in via environment** (`API_KEY`). Unset (the local-development default) disables the gate entirely, so existing frontend/API workflows and all pre-existing tests work unchanged. No hardcoded secrets anywhere; the key is compared with `hmac.compare_digest` (constant time).
- **Rate limiting is a per-client sliding window** (60 s), process-local (matches the documented single-worker deployment contract), keyed by API-key fingerprint or client IP (`X-Forwarded-For` → `X-Real-IP` → socket host). Distinct API keys get independent budgets.
- **Two scopes:** `onboarding` (repository onboarding + re-index; default 10/min — still protective because each request launches a minutes-long clone/index job) and `inference` (predict/analyze/experimental/SHAP explanations; default 30/min). `0` disables a limiter.
- **Endpoints protected:** `POST /api/v1/repositories`, `POST /api/v1/repositories/{id}/index`, `POST /api/v1/predict`, `POST /api/v1/analyze`, `POST /api/v1/experimental/predict`, `GET /api/v1/explanations/{sha}`. Cheap GETs (health, status, metrics, repository listing) stay open for monitoring and the frontend.
- **429 responses** carry a structured `rate_limit_exceeded` error and a `Retry-After` header (new optional `headers` support on `AppError`).
- **Frontend compatibility:** `apiClient` now attaches `X-API-Key` from an optional `VITE_API_KEY` env var; backend CORS allow-headers extended with `X-API-Key`; both `.env.example` files document the knob. Compose passes `API_KEY: "${API_KEY:-}"` from the host environment, so operators enable auth without editing files.

### Live verification (uvicorn with `API_KEY` set)
- `POST /api/v1/predict` without key → **401** `missing_or_invalid_api_key`; with valid key → **404** (handler reached); unprotected `GET /api/v1/metrics` → **200**.
- Test coverage: 401 for missing/wrong key, pass-through with correct key, protected GET and onboarding POST, default-disabled mode, inference 429 + `Retry-After`, independent per-key budgets, tighter onboarding limit, and limiter disable via `0`.

### Limitations (documented)
- Static single API key (no per-user identity, rotation, or OAuth) — appropriate for this deployment tier; multi-tenant auth remains post-MVP.
- The limiter is per-process: with `--workers > 1` (currently contracted to 1) each worker would hold its own window; a shared store (Redis) is the Stage 3+ path.
- No per-repository disk quota yet (audit H1 listed it; deferred to Stage 3 hardening with the cache/perf work).

---

## 3. H3 — NGINX Security Header Inheritance

**Problem:** NGINX drops server-level `add_header` directives in any `location` that declares its own `add_header`. The `/assets/` and `/` locations declared only `Cache-Control`, so `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` were absent from HTML, JS assets, and error responses.

**Fix (`frontend/nginx.conf`):** all three security headers are now repeated with `always` inside both `/assets/` and `/` (a code comment documents the inheritance trap), so headers are present on HTML, immutable assets, SPA fallback responses, and error responses. Routing (`try_files` SPA fallback), `proxy_pass` to the backend, caching (`expires 30d`, `public, immutable`, `no-cache`), and gzip are byte-for-byte preserved in behavior. `/api/`, `/health`, `/ready` locations define no `add_header` of their own and therefore inherit the server-level headers; backend responses additionally set their own headers.

**Regression checks:** `test_deployment_config.py` now parses `nginx.conf` location blocks and asserts the three headers (with `always`) exist in both static locations, plus baseline server headers and preserved routing/caching directives. NGINX binary is unavailable on this workstation, so `nginx -t` could not be run; the configuration is syntactically validated by the structural test and should be confirmed with `nginx -t` inside the frontend image at deploy time (documented in §7).

---

## 4. H4 — Git Clone Hardening

All applied in `ml/datasets/git_extractor.py` (both `clone_remote_repository_safely` and `clone_or_update_repository`):

1. **`-c http.followRedirects=false`** — blocks HTTP-redirect bypass of the host allowlist (GitHub does not redirect `.git` clones, so supported onboarding is unaffected).
2. **`-c core.symlinks=false`** — prevents symlink materialization in checkouts, eliminating filesystem-escape via crafted symlinked paths.
3. **DNS rebinding guard** — `_assert_remote_host_is_public()` resolves the clone host before cloning and rejects private/loopback/link-local/reserved/multicast addresses. DNS resolution failures are tolerated (git produces the authoritative error), protecting custom `ALLOWED_GIT_HOSTS` deployments beyond `github.com`.
4. **`GIT_TERMINAL_PROMPT=0`** in subprocess environments — no hanging credential prompts; clones fail fast.
5. **Depth cap alignment** — `Settings.clone_depth` default raised `500 → 2000` to match `max_indexed_commits=2000`, removing the silent history truncation mismatch (audit H4). Exposed via `CLONE_DEPTH` in `.env.example`.
6. Pre-existing protections retained: `core.hooksPath` empty dir (no hooks), `submodule.recurse=false`, `protocol.file.allow=never` for remote sources, URL scheme/credential/allowlist validation, `--` argument separators, timeouts, and post-clone validity checks.

**Bonus Windows reliability fix (discovered during verification):** `resolve_safe_subpath()` intermittently rejected valid paths on Windows because `Path.resolve()` can return `\\?\`-prefixed extended paths, breaking the containment comparison (observed ~60% flake in the multi-repository e2e test). Both sides of the traversal check are now normalized through `_strip_windows_extended_prefix()`, with a dedicated regression test. This hardens the filesystem-escape guard rather than weakening it.

---

## 5. Changed / Created Files

| File | Change |
|---|---|
| `backend/app/core/api_protection.py` | **New** — API key gate, sliding-window limiter, client identification |
| `backend/app/core/security.py` | Windows `\\?\` prefix normalization in `resolve_safe_subpath` |
| `backend/app/core/config.py` | `api_key`, `rate_limit_per_minute`, `onboarding_rate_limit_per_minute`, `clone_depth=2000` |
| `backend/app/core/exceptions.py` | Optional response `headers` on `AppError` (Retry-After) |
| `backend/app/main.py` | CORS allow-headers + `X-API-Key` |
| `backend/app/api/repositories.py` | Auth + onboarding rate limit on both POST endpoints |
| `backend/app/api/prediction.py` | Auth + inference rate limit on `/predict`, `/analyze` |
| `backend/app/api/experimental.py` | Auth + inference rate limit on `/predict` |
| `backend/app/api/explanations.py` | Auth + inference rate limit on SHAP explanations |
| `backend/ml/datasets/git_extractor.py` | Redirect/symlink/prompt hardening + DNS rebinding guard |
| `backend/tests/test_api_protection.py` | **New** — 5 auth/rate-limit tests |
| `backend/tests/test_git_clone_hardening.py` | **New** — 5 hardening tests incl. `\\?\` regression |
| `backend/tests/conftest.py` | Autouse limiter-state reset between tests |
| `frontend/nginx.conf` | Security headers in `/assets/` and `/` with `always` |
| `frontend/src/services/apiClient.ts` | Optional `X-API-Key` from `VITE_API_KEY` |
| `backend/.env.example`, `frontend/.env.example` | New knobs documented |
| `docker-compose.yml` | `API_KEY`, `RATE_LIMIT_*` environment passthrough |
| `PHASE_8_14_STAGE_2_REPORT.md` | **New** — this report |

(`test_multi_repository.py`, `test_api.py`, etc. carry Stage 1 test updates in the same working tree; no further changes in Stage 2.)

---

## 6. Verification Results

- **Backend: 86 passed, 0 failed** (run twice consecutively; the previously flaky multi-repo e2e is now stable at 6/6 in targeted repeats). 5 pre-existing warnings (audit M5), no new ones.
- **Live API-key gate:** 401 without/with wrong key, authorized pass with key, unprotected GET 200 (§2).
- **Frontend:** vitest 10/10 passed, oxlint 0 errors (11 pre-existing set-state-in-effect warnings — Stage 4 scope), production build (`tsc -b` + vite) succeeded.
- **Compose YAML:** validated programmatically; env passthrough present.
- **Production integrity:** 7/7 SHA-256 matches; boundary assertions green (§1).
- **Git hygiene:** working tree contains only intentional changes; zero secrets in diff; debug artifacts removed.

## 7. Limitations & Follow-ups

1. **No Docker/NGINX binary on this workstation** — `docker compose build`, container startup, and `nginx -t` remain to be executed on a Docker-capable host (same commands as the Stage 1 report; additionally set `API_KEY` on the host to exercise auth end-to-end through NGINX).
2. Disk-quota / repository-count cap on onboarding deferred to Stage 3.
3. Single static API key; per-user auth and a shared rate-limit store are post-MVP (audit missing-features list).
4. `resolve_safe_subpath` normalization returns plain paths; genuine >260-char layouts (not produced by current directory scheme) would need extended-length handling.

**Stage 2 complete. Stage 3 (performance, concurrency, logging, reproducibility) NOT started — awaiting approval.**
