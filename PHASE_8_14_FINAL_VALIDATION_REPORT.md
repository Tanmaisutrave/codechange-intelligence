# PHASE 8.14 — Final Validation Report

**Project:** CodeChange Intelligence  
**Validation date:** 2026-12-10  
**Phase scope:** Stages 1–4

## 1. Actual Test Results

| Check | Result |
|---|---|
| Backend pytest | **119 passed**, 5 warnings |
| New GitHub OAuth tests | **6 passed** |
| Frontend Vitest | **12 passed** across 5 test files |
| Frontend production build | **Passed** |
| Frontend oxlint | **Passed with 1 Fast Refresh warning** |
| Baseline integrity manifest | **7/7 hashes preserved** |
| Tracked secret-signature scan | **No matches** |
| Tracked `.env` files | **None** |
| Docker build | **Not run locally**; Docker executable unavailable |
| Live GitHub OAuth browser flow | **Not run**; credentials were not provided |

The frontend test suite count increased from 10 to 12 by adding authenticated/protected-route coverage.

## 2. Baseline SHA-256 Verification

| Artifact | SHA-256 | Match |
|---|---|---|
| `artifacts/models/feature_columns.json` | `ba5f5f4406...22dfee0167` | Yes |
| `artifacts/models/model_metadata.json` | `f3059da12c...b16d86c` | Yes |
| `artifacts/models/selected_model_pipeline.joblib` | `5f44a94a32...7964f` | Yes |
| `artifacts/explainability/global_feature_importance.json` | `155d680f17...c55d6dcc` | Yes |
| `data/raw/fastapi/commits.jsonl` | `93cf1b9f39...075a62` | Yes |
| `data/processed/fastapi/commit_labels.jsonl` | `5b854420d1...b12fb8c080` | Yes |
| `data/processed/fastapi/features/commit_features.jsonl` | `2388af7b2e...6344df47` | Yes |

The full baseline manifest reports `all_baseline_sha256_preserved=true`.

## 3. Security Checks

- OAuth Client Secret remains backend-only in environment variables.
- OAuth access tokens are exchanged and used by the backend only.
- OAuth state uses a random 32-byte token plus constant-time validation.
- Session IDs are cryptographically random and stored in SQLite server-side.
- Session and OAuth cookies are HttpOnly and SameSite=Lax.
- `AUTH_COOKIE_SECURE=true` must be used behind HTTPS.
- Existing API-key protection and rate limiting remain in place.
- Existing CORS, request-size, security-header, request-ID, and repository clone protections remain.
- Secret-signature and tracked `.env` scans found no committed secrets.

## 4. Deployment Verification

The frontend production build completed successfully. A Docker executable was unavailable on this workstation, so no Docker image build or container smoke test is claimed. `.github/workflows/ci.yml` now performs Docker builds and `docker compose config` on GitHub Actions runners.

## 5. Documentation

- README updated with architecture, setup, OAuth, Docker, API, model limitations, and known limitations.
- Stage 4 report documents implementation and remaining manual work.
- CI workflow documents backend/frontend/Docker/security execution.

## 6. Remaining Limitations

1. Real GitHub OAuth registration and callback verification require manual credentials.
2. SQLite is a single-node persistent session store; multi-node deployments need shared session storage.
3. Docker image build verification is delegated to CI and requires a Docker-capable runner.
4. Repository cancellation is not a backend interruption primitive; failed and cancelled-style states are surfaced and retryable.
5. Live HTTPS/deployed-origin verification is not available locally.
6. No production model or experimental model artifact was promoted or modified.
