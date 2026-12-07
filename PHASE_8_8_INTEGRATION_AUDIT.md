# Phase 8.8 — Backend Prediction & Frontend Integration Audit

## 1. Existing Backend Inventory

### Implemented Entrypoints & Routes
- **Application factory:** `backend/app/main.py` (`create_app()`), exposing `app`.
- **Exception handling:** `backend/app/core/exceptions.py` (`AppError` JSON error contract `{ "error": { "code", "message", "details" } }`).
- **Existing routes:**
  - `GET /health` (`backend/app/api/health.py`) — returns `HealthResponse` (`status`, `app_name`, `version`, `environment`, `model_loaded`, `timestamp_utc`). Currently hardcodes `model_loaded=False`.
  - `GET /api/v1/status` (`backend/app/api/status.py`) — returns `StatusResponse` (`status="phase_8_2_data_pipeline"`, `candidate_repositories_count`, `data_dirs_ready`, `observation_window_days`, `ml_model_status="not_trained"`). Preserved by existing `tests/test_api.py`.
  - `GET /api/v1/explanations/{commit_sha}?repo_id=fastapi` (`backend/app/api/explanations.py`) — implemented in Phase 8.7 via `explanation_service.py` (`CachedLocalExplainerState`). Returns `CommitExplanationResponse` with positive-class SHAP values, rolled-up top contributors, human-readable non-causal summaries, and additivity check.

### Existing ML & Data Artifacts Ready on Disk
- **Git & Feature Data (`fastapi/fastapi`):**
  - Cloned repository: `backend/data/raw/fastapi/repo/` (`8,192` commits, HEAD `0124309edd2a59c8413716739e267c4f4e6e2d14`)
  - Commits: `backend/data/raw/fastapi/commits.jsonl`
  - Quality report & SZZ labels: `fastapi_data_quality.json`, `commit_labels.jsonl`, `szz_traces.jsonl`, `verified_bug_fixes.jsonl`, `label_quality_summary.json`
  - Engineered features: `backend/data/processed/fastapi/features/commit_features.jsonl` (`8,192` records x `68` features), `feature_schema.json`, `feature_quality_summary.json`
- **Trained Models (`backend/artifacts/models/`):**
  - Selected pipeline: `selected_model_pipeline.joblib` (`RandomForestClassifier` with `SimpleImputer(strategy="median", add_indicator=True)`, expanded `83` transformed inputs)
  - Alternate baselines: `logistic_regression_pipeline.joblib`, `random_forest_pipeline.joblib`, `xgboost_pipeline.joblib`
  - Metadata & Metrics: `model_metadata.json`, `feature_columns.json`, `training_config.json`, `model_comparison.json`, `evaluation_metrics.json`, `confusion_matrices.json`, `threshold_selection_report.json`
- **SHAP Artifacts (`backend/artifacts/explainability/`):**
  - `global_feature_importance.json`, `global_shap_summary.json`, `local_commit_explanations.jsonl`, `explainability_metadata.json`, PNG plots.
- **Persistence directory:** `backend/storage/` (contains only `__init__.py`; no SQL/JSONL prediction history persisted yet).

### Missing Backend Capabilities Required for Phase 8.8
1. **CORS middleware:** No `CORSMiddleware` configured in `backend/app/main.py` for browser access from Vite dev/preview (`http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`, etc.).
2. **Versioned Health Route Alias:** Existing route is `GET /health`, while Step 2 lists `GET /api/v1/health` (adding `/api/v1/health` alongside existing `/health` supports both without breaking `test_api.py`).
3. **Repositories Endpoint (`GET /api/v1/repositories` + `GET /api/v1/repositories/{repo_id}/commits`):** Needed so frontend loads real indexed repositories (`fastapi` / `fastapi/fastapi`) and browsable extracted commits with real commit metadata and optional prediction/label context.
4. **Prediction Endpoint (`POST /api/v1/predict`) & Analyze Endpoint (`POST /api/v1/analyze`):**
   - Must validate request (`repo_id`, `commit_sha`), load `selected_model_pipeline.joblib`, `feature_columns.json`, `model_metadata.json`.
   - Must compute features point-in-time (`<= t_c` with zero future commit or label leakage) either from verified indexed `commit_features.jsonl` or on-demand via an **inference feature builder** operating solely on the target commit, `parent_shas[0]`, and earlier repo commits (`< t_c`) inside `backend/data/raw/<repo>/repo/`.
   - Must validate feature count (`68`) and numeric types, apply the fitted preprocessing + classifier pipeline, apply documented threshold (`0.70`), classify risk (`Low` / `Medium` / `High` / `Critical` + binary `predicted_class`), record prediction into persistent storage (`backend/storage/analysis_history.jsonl`), and return prediction + explanation availability (without fabricating file-level defect probabilities).
5. **History Endpoint (`GET /api/v1/history`):** Read real persisted prediction/analysis runs from `backend/storage/analysis_history.jsonl` (returning a clean empty list when none exist yet).
6. **Metrics Endpoint (`GET /api/v1/metrics`):** Serve real evaluation metrics, model comparison, selected model & threshold, dataset split stats, global SHAP feature importance, confusion matrices, and calibration/limitations directly from `backend/artifacts/models/*.json` and `backend/artifacts/explainability/global_feature_importance.json`.

---

## 2. Existing Frontend Inventory

### Application Architecture & Design System
- **Stack:** React `19.3.1`, TypeScript `~7.0.2`, Vite `8.4.0`, Tailwind CSS `v4.3.5`, `react-router-dom v7`, `lucide-react`, `framer-motion`.
- **Visual identity (to be preserved untouched):** Editorial light stone/ivory workspace (`#F3F1E8`, `#EAE7DC`), obsidian technical cards (`#1B1C19`, `#31322C`), terracotta primary accents (`#C65E3D`), sage/amber/crimson risk palette (`#72947B`, `#D99442`, `#D95749`), serif display (`--font-serif`) + monospace telemetry (`--font-mono-label`, `--font-mono-code`).
- **Existing API layer:** None (`src/services/` or `src/api/` does not exist; `.env.example` does not exist).

### Pages & Current Data Sources
| Route | Page Component | Current Source | Integration Plan |
| --- | --- | --- | --- |
| `/` | `LandingPage.tsx` | Marketing fixtures (`landingData.ts`, `marketingData.ts`) | Preserve marketing showcase untouched |
| `/app` | `AppOverviewPage.tsx` | `dashboardData.ts` (`REPO_DASHBOARD_DATA`) | Connect to real `/api/v1/health`, `/api/v1/repositories`, `/api/v1/metrics`, `/api/v1/history`; clearly show live telemetry + honest empty state when history is empty (or separate optional Demo toggle) |
| `/app/repositories` | `RepositoriesPage.tsx` | `repositoryData.ts` | Load real indexed repositories from `/api/v1/repositories` + real scan/analyze trigger (`/api/v1/analyze`) with explicit mvp indexed-repo limitation notice |
| `/app/commits` | `CommitIntelligencePage.tsx` | `commitData.ts` (`DEMO_COMMITS`) | Load real commits for selected indexed repo + real "Analyze Commit Risk" (`POST /api/v1/predict` / `POST /api/v1/analyze`), showing real probability, risk tier, threshold, model metadata, timestamp, and link to SHAP |
| `/app/files` | `FileRiskExplorerPage.tsx` | `fileRiskData.ts` | Clearly display commit-level limitation banner explaining the trained ML model predicts **commit-level** defect risk (not standalone file-level ML probabilities) while surfacing real changed-file & historical SZZ/churn evidence from analyzed commits/repositories |
| `/app/dependencies` | `DependencyGraphPage.tsx` | `dependencyData.ts` | Preserve existing demo visualization clearly labeled `ILLUSTRATIVE DEMO DATA` (no backend AST/import graph service implemented yet) |
| `/app/model-insights` | `ModelInsightsPage.tsx` + `ModelOverviewCard`, `EvaluationMetricsGrid`, `GlobalFeatureImportance`, `ShapExplanation` | `modelInsightsData.ts` | Connect directly to `/api/v1/metrics` and `/api/v1/explanations/{commit_sha}`, rendering real Random Forest / XGBoost / Logistic Regression metrics, threshold `0.70`, global SHAP rankings, and live commit SHAP waterfall/drivers |
| `/app/history` | `AnalysisHistoryPage.tsx` | `analysisHistoryData.ts` | Connect to `GET /api/v1/history` returning real persisted predictions (clean empty state before first analysis run!) |
| `/app/settings` | `SettingsPage.tsx` | `localStorage` demo prefs | Display real API connection check (`/api/v1/health`, `/api/v1/status`), backend version, model status, and non-secret runtime info |

---

## 3. Model Inference Limitations & Proposed Architecture

1. **Indexed Repository MVP Scope:** Real-time prediction and on-demand feature engineering support repositories already cloned and indexed under `backend/data/raw/<repo_id>/` (`fastapi/fastapi` is ready with `8,192` commits). Arbitrary remote GitHub URLs are not cloned dynamically inside request handlers (explicit `404`/`422` validation message returned).
2. **Uncalibrated Probability Output:** `RandomForestClassifier(class_weight="balanced_subsample")` outputs tree-vote proportions under balanced class weighting (`base_value=0.5`, frozen threshold `0.70`), NOT Platt/isotonic calibrated probabilities (`calibration_reliable=false` on 4-positive validation set). Responses must clearly indicate `probability_calibrated: false` and not claim calibrated probabilities.
3. **Commit-Level Only Prediction:** File-level probabilities are not fabricated; per-commit changed files and historical churn/path indicators are clearly labeled as commit-level inputs/context rather than standalone file risk scores.
4. **Point-in-Time Single-Commit Inference Builder:** Implemented cleanly using existing `commit_features`, `developer_features`, `file_history_features`, `entropy_features`, `ast_features` (`GitBlobReader`), and `temporal_features` restricted strictly to `author_timestamp_epoch < target_commit.author_timestamp_epoch`, matching exact `68`-feature order verified by `feature_columns.json`.
