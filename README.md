# CodeChange Intelligence

**Predict. Explain. Prevent.**

CodeChange Intelligence is an explainable commit-risk platform for repository onboarding, commit analysis, feature extraction, ML inference, SHAP explanations, and historical review.

## Features

- Direct access to the workspace and dashboard without GitHub OAuth login
- GitHub repository onboarding, validation, indexing, re-indexing, and polling (public HTTPS repositories)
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
        | REST (optional X-API-Key header)
        v
FastAPI backend
  |-- API-key protection and sliding-window rate limits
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
- Storage: JSONL indexes and filesystem artifacts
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
| `CORS_ORIGINS` | Allowed frontend origins | local Vite origins |
| `GITHUB_TOKEN` | Optional acquisition-script PAT | unset |

### Frontend

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend origin or `/` for same-origin proxy |
| `VITE_API_KEY` | Optional API key matching backend `API_KEY` |

## Direct Workspace Access

Users can open `/` (landing page) or `/app` (application dashboard) directly without signing in via GitHub OAuth. Public GitHub HTTPS repositories can be onboarded and analyzed directly through the Repositories workspace and API. Optional `API_KEY` protection (`X-API-Key` header) and per-client sliding-window rate limiting protect expensive onboarding, inference, and explanation endpoints when enabled.

## API

OpenAPI: `/docs`

Important endpoint groups:

- `/api/v1/repositories`
- `/api/v1/repositories/{repo_id}/status`
- `/api/v1/repositories/{repo_id}/index`
- `/api/v1/repositories/{repo_id}/commits`
- `/api/v1/repositories/{repo_id}/dependencies`
- `/api/v1/repositories/{repo_id}/file-risks`
- `/api/v1/predict`
- `/api/v1/history`
- `/api/v1/experimental/predict`
- `/api/v1/explanations`
- `/api/v1/metrics/*`

Expensive inference, onboarding, and explanation endpoints support optional `X-API-Key` authentication and sliding-window rate limits without requiring an OAuth login session.

### File Risk Explorer API & Methodology

`GET /api/v1/repositories/{repo_id}/file-risks` exposes per-file heuristic risk indicators for an indexed repository. It supports query parameters `risk_category` (`HIGH`, `MEDIUM`, `LOW`, `UNAVAILABLE`), `search`, `language`, `sort_by` (`risk_score`, `churn`, `commit_count`, `cyclomatic_complexity`, `file_path`), `sort_order` (`asc`, `desc`), `limit` (`1..500`, default `100`), and `offset` (`>= 0`).

- **Indicator vs. Production ML Boundary**: File-level scores (`0–100`, `formula_version: file_risk_v1`, `indicator_type: heuristic_static_historical_indicator`) are deterministic heuristics built from four weighted signal groups: Historical Churn (`0.35`), Structural Complexity (`0.30`), Dependency Coupling (`0.20`), and Ownership Dispersion (`0.15`), requiring at least `0.30` active signal weight before emitting a numeric score. They are **not** calibrated defect probabilities and never reuse commit-level `baseline_v1_68` ML probabilities.
- **Classification Boundaries**: `HIGH` (`risk_score >= 45.0`), `MEDIUM` (`22.0 <= risk_score < 45.0`), `LOW` (`risk_score < 22.0`), and `UNAVAILABLE` (`risk_score is null` — binary assets, documentation files, or files with insufficient signal coverage).
- **Lifecycle & Caching**: Persisted per-repository risk outputs under `data/repositories/<repo_id>/risk/file_risks.json` (or `data/processed/<repo_id>/risk/file_risks.json`) are invalidated when indexing/re-indexing starts, checked against the current `head_sha` and `formula_version` to prevent stale scores, and served from an LRU-cached file reader for paginated queries.
- **Known Limitations**: High-churn configuration or manifest files (for example `pyproject.toml` or CI workflows) can score high strictly from historical churn and contributor dispersion while structural AST metrics remain `null`; deleted files are excluded once re-indexed from the active `HEAD` working tree; and working trees exceeding `max_files=5000` are deterministically bounded to the first 5,000 lexicographical paths.

### Model Intelligence (Transparency Center)

Available at `/app/model-insights`, Model Intelligence explains the active production classifier (`random_forest` / `baseline_v1_68`, `68` base commit-level features, frozen threshold `0.70`, uncalibrated tree-vote scores) using live data from `GET /api/v1/metrics`, `GET /api/v1/health`, and `GET /api/v1/explanations/{commit_sha}`:

- **Your Active Model**: Plain-language overview, live metadata (model name, Random Forest algorithm, `v0.1.0` version, status, training date, 68 features, cutoff `0.70`, uncalibrated probability status), an expandable 6-step *"How does it work?"* workflow, and interactive technical term definitions.
- **How Well Does the Model Perform?**: Evaluates held-out Test and Validation metrics across **ROC-AUC** (ranking ability across thresholds—never classification accuracy), **PR-AUC** (rare-class precision-recall trade-off), **Precision**, **Recall**, **F1-Score**, and **Confusion Matrix** counts (`TP`, `FP`, `FN`, `TN`) with beginner-friendly guides.
- **What Data Was Used?**: Displays the chronological `fastapi` splits (**Training:** `4,761` commits / `39` pos / `4,722` neg; **Validation:** `1,021` commits / `4` pos / `1,017` neg; **Testing:** `1,020` commits / `27` pos / `993` neg; `1,390` unknown excluded) with proportional class imbalance bars.
- **Why Did the Model Make This Prediction? (SHAP)**: Explains overall model influence (`Global TreeSHAP` rankings paired with schema-backed feature descriptions) alongside commit-specific diverging positive/negative SHAP attributions.
- **Compare Machine Learning Models**: Benchmarks comparable `fastapi` baseline candidates (`Logistic Regression`, `Random Forest` active production, `XGBoost`) while isolating non-comparable/experimental models evaluated on external cohorts (`auto_promote_experimental = false`).
- **What Should You Know About This Model?**: Explains training data scope (`fastapi` only), small validation positives (`4` commits), uncalibrated tree-vote probabilities, and `180-day` Refined SZZ proxy-negative labels (absence of a linked bug fix within 180 days is not proof of bug absence).

### Analysis History (Audit Center)

Available at `/app/history` and backed by `GET /api/v1/history`, Analysis History provides an interactive historical audit log of commit-level predictions persisted by `POST /api/v1/predict` and `POST /api/v1/analyze`:

- **What an Entry Represents**: Each record (`analysis_id`) is an immutable snapshot of a specific prediction run—including repository metadata, commit SHA, commit message, UTC timestamp, uncalibrated model score, decision threshold, risk tier (`Low`, `Medium`, `High`, `Critical`), model name/version, and analysis source (`predict`, `analyze`, or `unknown` for legacy rows). Legitimate repeat runs on the same commit remain individually inspectable (highlighted with repeat-run indicators rather than merged), while accidental identical-burst writes with matching `idempotency_key` are suppressed.
- **Search, Filtering & Sorting**: `GET /api/v1/history` queries a synchronized SQLite index alongside `storage/analysis_history.jsonl`, supporting case-insensitive partial `search` (repository name/ID, commit SHA, message headline, model name), `risk_tier` (`HIGH`, `CRITICAL`, `MEDIUM`, `LOW`), `repository_id`, `model_name`, `analysis_source`, `prediction_status`, inclusive UTC `date_from`/`date_to` ranges, and stable multi-key sorting (`analyzed_at_utc`, `risk_probability`, `risk_tier`, `repository_name`) with `summary` statistics (`distinct_repositories`, `distinct_commits`, tier breakdown).
- **Pagination & Actions**: Supports bounded server-side pages (`page`, `page_size` up to `500`, default `25` in the Audit Center UI and `100` in the API, plus backward-compatible `limit`/`offset`), inline SHA copying, an event details inspector, and conditional `View Commit` / `View SHAP` navigation (enabled only when the repository is indexed and SHAP explanations are supported).
- **Prediction vs. Confirmed Bug Outcome**: History records capture the risk estimate produced at analysis time using uncalibrated probabilities relative to the `0.70` threshold. Neither an elevated probability nor an `analyze` entry constitutes proof of a confirmed defect outcome.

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

- The repository job system is process-local and JSONL-backed; restart reconciliation marks interrupted jobs as failed.
- Cancel requests are not yet a safe interruption primitive; failed/cancelled external states are surfaced as errors and can be retried.
- Analysis history persists events in append-only JSONL paired with a local SQLite query index rather than a multi-node distributed database.
