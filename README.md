# CodeChange Intelligence

**Predict. Explain. Prevent.**

CodeChange Intelligence is an explainable commit-risk platform for repository onboarding, commit analysis, feature extraction, ML inference, SHAP explanations, and historical review.

## Features

- GitHub OAuth sign-in with server-side sessions
- Protected React application routes and profile/logout controls
- GitHub repository onboarding, validation, indexing, re-indexing, and polling
- Commit-level production predictions at threshold `0.70`
- Experimental, isolated multi-language inference
- SHAP explainability and model metrics
- Dependency and file-risk visualizations
- Paginated analysis history
- API-key protection and rate limiting
- Request correlation IDs and structured error handling

## Architecture

```text
React 19 / Vite frontend
        |
        | REST + HttpOnly session cookie
        v
FastAPI backend
  |-- GitHub OAuth and SQLite server sessions
  |-- Repository onboarding and indexing jobs
  |-- Production and experimental ML services
  |-- SHAP explainability
  `-- JSONL / artifact-backed storage
```

The production model is commit-level Random Forest `baseline_v1_68`. The threshold is `0.70`. Production probabilities are **not claimed to be calibrated**. Experimental artifacts remain isolated and are never automatically promoted.

## Supported Languages

Python, JavaScript, TypeScript, Java, and Go. Parser coverage varies by deployment; the API reports feature availability and domain warnings instead of fabricating unsupported file-level scores.

## Technology Stack

- Frontend: React 19, TypeScript, Vite, Tailwind CSS, Framer Motion, React Router, Vitest
- Backend: Python 3.12, FastAPI, Pydantic, Uvicorn, scikit-learn, NumPy, SciPy, joblib, XGBoost, SHAP
- Analysis: Git, tree-sitter parsers, Rolldown AST tooling
- Storage: JSONL indexes, filesystem artifacts, SQLite OAuth sessions
- Deployment: Docker, Docker Compose, NGINX

## Installation

### Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: `http://127.0.0.1:8000/docs`

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

For same-origin Docker deployment, set `VITE_API_BASE_URL=/`.

## Environment Variables

### Backend

| Variable | Purpose | Default |
|---|---|---|
| `API_KEY` | Optional static key for expensive endpoints | unset |
| `RATE_LIMIT_PER_MINUTE` | Sliding-window inference limit | `30` |
| `ONBOARDING_RATE_LIMIT_PER_MINUTE` | Repository onboarding limit | `10` |
| `GITHUB_OAUTH_CLIENT_ID` | GitHub OAuth App Client ID | unset |
| `GITHUB_OAUTH_CLIENT_SECRET` | GitHub OAuth App Client Secret (backend only) | unset |
| `GITHUB_OAUTH_CALLBACK_URL` | GitHub OAuth callback | local callback |
| `FRONTEND_URL` | Post-login redirect origin | `http://localhost:5173` |
| `AUTH_SESSION_TTL_SECONDS` | Persistent session lifetime | `604800` |
| `AUTH_COOKIE_SECURE` | Set `true` behind HTTPS | `false` |
| `CORS_ORIGINS` | Allowed frontend origins | local Vite origins |
| `GITHUB_TOKEN` | Optional acquisition-script PAT | unset |

### Frontend

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend origin or `/` for same-origin proxy |
| `VITE_API_KEY` | Optional API key matching backend `API_KEY` |

## GitHub OAuth Setup

1. Create a GitHub OAuth App.
2. Set the Authorization callback URL to the exact backend callback:
   - Local: `http://127.0.0.1:8000/api/v1/auth/github/callback`
   - Production: `https://your-domain/api/v1/auth/github/callback`
3. Store the Client ID and Secret only in backend environment variables. Never add the secret to `VITE_*` variables or frontend source.
4. Set `AUTH_COOKIE_SECURE=true` for HTTPS deployments.
5. The application requests only GitHub's `read:user` scope and does not request repository write permissions.
6. OAuth state is validated with an HttpOnly, short-lived cookie. Access tokens are exchanged only by the backend and are never returned to or stored in the frontend.

## API

OpenAPI: `/docs`

Important endpoint groups:

- `/api/v1/auth/github/login`, `/callback`, `/me`, `/logout`
- `/api/v1/repositories`
- `/api/v1/repositories/{repo_id}/status`
- `/api/v1/repositories/{repo_id}/index`
- `/api/v1/repositories/{repo_id}/commits`
- `/api/v1/predict`
- `/api/v1/history`
- `/api/v1/experimental/predict`
- `/api/v1/explanations`
- `/api/v1/metrics/*`

Protected OAuth routes are identified by the session cookie. Existing expensive endpoints continue to support optional `X-API-Key` authentication and rate limits.

## Docker

```bash
docker compose config
docker compose build
docker compose up
```

Docker builds should be verified in CI or on a Docker-capable host. The application does not claim container deployment is verified unless an actual build and smoke test succeed.

## Testing

```bash
cd backend
python -m pytest -q
```

```bash
cd frontend
npm run lint
npm run test
npm run build
```

GitHub Actions runs backend tests, frontend lint/tests/build, Docker builds/config validation, and secret-signature checks.

## Model Limitations

- Production risk is commit-level, not independently file-level.
- The Random Forest threshold is `0.70`.
- The production pipeline is not claimed calibrated.
- Cross-language and cross-repository performance must be interpreted according to the published evaluation reports.
- Experimental models are not automatically promoted.
- SHAP availability depends on the model/artifact type and supported feature coverage.

## Known Limitations

- SQLite sessions are suitable for single-node deployments; use a shared Redis/database session store for horizontal multi-worker or multi-node production.
- The repository job system is process-local and JSONL-backed; restart reconciliation marks interrupted jobs as failed.
- Cancel requests are not yet a safe interruption primitive; failed/cancelled external states are surfaced as errors and can be retried.
- Live Docker/HTTPS OAuth verification requires real infrastructure credentials and cannot be proved by CI alone.
- Repository history UI uses bounded JSONL pagination and is not an indexed database at very large scale.

## Reports

See `PHASE_8_14_STAGE_1_REPORT.md`, `PHASE_8_14_STAGE_2_REPORT.md`, `PHASE_8_14_STAGE_3_REPORT.md`, `PHASE_8_14_STAGE_4_REPORT.md`, and `PHASE_8_14_FINAL_VALIDATION_REPORT.md`.
