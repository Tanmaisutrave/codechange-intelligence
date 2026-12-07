# Phase 8.8 — Backend Prediction API & Frontend Integration Report

**Project:** CODECHANGE INTELLIGENCE — *Predict. Explain. Prevent.*  
**Tagline:** Smarter Code. Safer Deployments.  
**Target Indexed Repository (MVP):** `fastapi/fastapi` (`backend/data/raw/fastapi/repo/`)

---

## 1. Objective

Phase 8.8 connects the completed FastAPI machine-learning backend (Phases 8.1–8.7) to the existing React + TypeScript + Tailwind frontend without redesigning the application UI, without altering upstream raw/SZZ/feature datasets or retraining models, and without introducing synthetic predictions, fabricated file-level probabilities, or exposed secrets.

---

## 2. System Architecture & Data Flow

The integrated application follows an end-to-end client–server architecture:

1. **React + Vite Frontend (`frontend/`)** communicates with the FastAPI backend via a typed service layer (`src/services/*.ts` and `src/types/api.ts`) configured through `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`).
2. **FastAPI Application (`backend/app/main.py`)** enables `CORSMiddleware` for Vite dev and preview origins (`http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`, `http://127.0.0.1:4173`) and exposes REST endpoints across `health`, `status`, `repositories`, `prediction`, and `explanations` routers.
3. **Online Inference & Persistence (`backend/ml/features/inference_builder.py`, `backend/storage/history_store.py`)**:
   - Looks up indexed commit metadata and builds the 68 commit-level features strictly from history `< t_c`.
   - Scores the commit using the frozen Phase 8.6 model pipeline (`selected_model_pipeline.joblib`, `random_forest`, threshold `0.70`).
   - Computes commit-level SHAP explanations via the Phase 8.7 explainer service (`GET /api/v1/explanations/{commit_sha}`).
   - Appends completed analyses to `backend/storage/analysis_history.jsonl`.

---

## 3. Backend Inference & API Endpoints

The following endpoints are registered and verified:

| Method & Path | Purpose | Key Behavior |
|---|---|---|
| `GET /health` | Phase 8.2 legacy health endpoint | Retained for Phase 8.2 test parity (`model_loaded=False`). |
| `GET /api/v1/health` | Runtime API & model health | Dynamically reports `model_loaded` based on `selected_model_pipeline.joblib` existence. |
| `GET /api/v1/status` | Backend service status | Existing status check returning HTTP 200. |
| `GET /api/v1/repositories` | Indexed repository catalog | Returns repository summary metadata (currently `fastapi/fastapi`, 8,192 commits). |
| `GET /api/v1/repositories/{repo_id}/commits` | Indexed commit browser | Lists commits for the indexed repository. |
| `POST /api/v1/predict` | Commit-level defect risk scoring | Runs inference using existing feature builders / frozen model pipeline without persisting history. |
| `POST /api/v1/analyze` | Full commit analysis & persistence | Scores commit, links SHAP explanation metadata, and persists record to `AnalysisHistoryStore`. |
| `GET /api/v1/history` | Persisted analysis history | Returns recorded analyses from `backend/storage/analysis_history.jsonl`, or an empty list message before first run. |
| `GET /api/v1/metrics` | Model metrics & training overview | Serves Phase 8.6 metrics (model `random_forest`, threshold `0.7`, `68` features) with local filesystem `artifact_path` stripped. |
| `GET /api/v1/explanations/{commit_sha}` | SHAP local commit explanation | Returns SHAP attribution values and `additivity_check` verification (`passed=True`). |

Validation errors on malformed commit SHAs return structured HTTP 400 errors (e.g., `invalid_commit_sha`).

---

## 4. Zero Future Leakage Guarantee

`backend/ml/features/inference_builder.py` (`extract_single_commit_record`, `build_inference_features_for_commit`) reuses the Phase 8.5 6-group feature architecture while computing commit features strictly prior to the target commit timestamp (`< t_c`), excluding future commits and future defect labels. This guarantee is covered by `test_online_inference_feature_builder_zero_future_leakage` in `backend/tests/test_prediction_api.py`.

---

## 5. Frontend API Integration & Environment Configuration

- Added `frontend/.env.example` defining `VITE_API_BASE_URL=http://127.0.0.1:8000` and ensured `.env` is ignored in `frontend/.gitignore`.
- Created `frontend/src/types/api.ts` for strict TypeScript API contracts.
- Implemented `frontend/src/services/apiClient.ts` (`getApiBaseUrl`, `requestJson`, `ApiClientError`, `formatApiError`) and resource clients:
  - `healthService.ts`
  - `repositoryService.ts`
  - `predictionService.ts`
  - `metricsService.ts`
- Added `frontend/src/components/app/BackendStatusNotice.tsx` to display explicit backend connectivity, loading, and unavailability banners cleanly.

---

## 6. Connected UI Pages & State Handling

Workspace state (`frontend/src/layouts/workspaceContext.ts` and `AppLayout.tsx`) loads real backend repositories via `fetchRepositories()` and propagates live state to the application pages with explicit Loading, Error, Empty, and Unavailable handling:

- `AppOverviewPage.tsx`: Displays real repository, health, metrics, and persisted analysis overview data.
- `RepositoriesPage.tsx`: Lists indexed backend repository metadata and commits.
- `CommitIntelligencePage.tsx`: Runs live `POST /api/v1/analyze` and `GET /api/v1/explanations/{commit_sha}` workflows for selected commits and renders SHAP attributions and risk categories (`Critical >= 0.85`, `High >= 0.70`, `Medium >= 0.35`, `Low < 0.35`).
- `FileRiskExplorerPage.tsx`: Surfaces changed-file context while explicitly displaying the backend disclaimer that predictions are commit-level only (`file_risk_model_supported: false`).
- `ModelInsightsPage.tsx`: Displays frozen model evaluation metrics (`random_forest`, threshold `0.7`, `68` features) fetched from `GET /api/v1/metrics`.
- `AnalysisHistoryPage.tsx`: Fetches and displays persisted analysis records from `GET /api/v1/history`, showing a clean empty state when no predictions have been persisted yet.
- `SettingsPage.tsx`: Displays backend API connectivity, model load status, and environment configuration status without exposing credentials.
- `DependencyGraphPage.tsx`: Left intact and explicitly labeled as demo data (not backed by a live graph API).

---

## 7. Persistence & Analysis History Storage

- Implemented `AnalysisHistoryStore` in `backend/storage/history_store.py`, persisting analyzed commits to `backend/storage/analysis_history.jsonl`.
- Configured `storage_dir` in `backend/app/core/config.py`.
- Added `storage/*.jsonl` to `backend/.gitignore` so runtime prediction logs are not tracked as source artifacts.

---

## 8. Model Calibration & Granularity Disclaimers

Both backend API responses and connected frontend views preserve strict scientific transparency:

- **Uncalibrated Probabilities (`probability_calibrated: false`):** Output scores come directly from the class-weighted `random_forest` model vote proportions rather than post-hoc probability calibration.
- **Decision Threshold Alignment:** `predicted_class == 1` if and only if `prob >= 0.70` (the selected threshold). Risk tiers map deterministically: `Critical` (`>= 0.85`), `High` (`>= 0.70`), `Medium` (`>= 0.35`), `Low` (`< 0.35`).
- **Commit-Level Only (`file_risk_model_supported: false`):** The trained model predicts defect risk at the commit level; no synthetic per-file risk probabilities are generated.

---

## 9. Files Created & Modified

### Modified Files
- `backend/.gitignore`
- `backend/app/api/health.py`
- `backend/app/core/config.py`
- `backend/app/main.py`
- `frontend/.gitignore`
- `frontend/src/layouts/AppLayout.tsx`
- `frontend/src/layouts/workspaceContext.ts`
- `frontend/src/pages/app/AnalysisHistoryPage.tsx`
- `frontend/src/pages/app/AppOverviewPage.tsx`
- `frontend/src/pages/app/CommitIntelligencePage.tsx`
- `frontend/src/pages/app/FileRiskExplorerPage.tsx`
- `frontend/src/pages/app/ModelInsightsPage.tsx`
- `frontend/src/pages/app/RepositoriesPage.tsx`
- `frontend/src/pages/app/SettingsPage.tsx`

### Created Files
- `PHASE_8_8_INTEGRATION_AUDIT.md`
- `PHASE_8_8_INTEGRATION_REPORT.md` (this report)
- `backend/app/api/prediction.py`
- `backend/app/api/repositories.py`
- `backend/app/schemas/prediction.py`
- `backend/app/services/metrics_service.py`
- `backend/app/services/prediction_service.py`
- `backend/app/services/repository_index_service.py`
- `backend/ml/features/inference_builder.py`
- `backend/storage/history_store.py`
- `backend/tests/test_prediction_api.py`
- `frontend/.env.example`
- `frontend/src/components/app/BackendStatusNotice.tsx`
- `frontend/src/services/apiClient.ts`
- `frontend/src/services/healthService.ts`
- `frontend/src/services/metricsService.ts`
- `frontend/src/services/predictionService.ts`
- `frontend/src/services/repositoryService.ts`
- `frontend/src/types/api.ts`

---

## 10. Upstream Artifact Integrity Verification

Verified SHA-256 checksums confirmed that upstream Phase 8.2–8.7 datasets and artifacts remain untouched:

- Commits dataset (`commits_ok=True`): `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`
- SZZ labels (`labels_ok=True`): `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080`
- Feature dataset (`features_ok=True`): `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47`
- Selected model (`model_ok=True`): `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`
- SHAP artifacts (`shap_ok=True`): `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc`

---

## 11. Verification Evidence

### Backend Automated Test Suite
Executed from `backend/` after the final backend edits:
- Command: `.\.venv\Scripts\python.exe -m pytest -v`
- Result: **`39 passed, 8 warnings in 46.38s`** (`0` failures, `0` skipped)
- Warnings observed: Starlette `httpx`/`HTTP_422_UNPROCESSABLE_ENTITY` deprecation notices, Pydantic `Field(example=...)` notices in `app/schemas/common.py`, and upstream SHAP `np.random.seed` `FutureWarning` / `_force_matplotlib.py` `RuntimeWarning`.

### Frontend Lint & Production Build
Executed from `frontend/` after the final frontend edits:
- Lint (`pnpm run lint`, `oxlint`): Exited `0` — `Found 8 warnings and 0 errors. Finished in 89ms on 105 files with 116 rules` (warnings are `react(set-state-in-effect)` notices in `AppLayout.tsx`, `AppOverviewPage.tsx`, `RepositoriesPage.tsx`, `CommitIntelligencePage.tsx`, `FileRiskExplorerPage.tsx`, `ModelInsightsPage.tsx`, `AnalysisHistoryPage.tsx`, and `SettingsPage.tsx`).
- Build (`pnpm run build`, `tsc -b && vite build`): Exited `0` — built `2726 modules` in `2.19s`.

### Live Full-Stack HTTP & CORS End-to-End Probe
Tested against live `uvicorn app.main:app --host 127.0.0.1 --port 8000` and `vite preview --host 127.0.0.1 --port 5173`:
- Vite Preview (`http://127.0.0.1:5173/app`): HTTP `200`, `html_has_root=True`
- `GET /api/v1/health`: HTTP `200`, `model_loaded=True`, `cors=http://127.0.0.1:5173`
- CORS Preflight (`OPTIONS`): HTTP `200`, `Access-Control-Allow-Origin: http://127.0.0.1:5173`, methods `GET, POST, OPTIONS`
- `GET /api/v1/repositories`: HTTP `200`, `1` repository, `8192` commits
- `GET /api/v1/history` (before analyze): HTTP `200`, `0` records (`No real commit predictions have been persisted yet. Analyze a commit to record history.`)
- `GET /api/v1/metrics`: HTTP `200`, model `random_forest`, threshold `0.7`, `68` features
- `POST /api/v1/analyze` (commit `410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327`): HTTP `200`, probability `0.48994474`, risk category `Medium`, `file_risk_model_supported=False`
- `GET /api/v1/history` (after analyze): HTTP `200`, `1` record (`410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327`)
- `GET /api/v1/explanations/410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327`: HTTP `200`, prediction `0.48994474`, `additivity_check.passed=True`
- Invalid SHA error check: HTTP `400`, `invalid_commit_sha`

### Browser Subagent Verification Limitation
Visual Chrome DevTools QA verification could not be executed in this environment because Google Chrome DevTools remote debugging was unavailable on the host (`Could not find DevToolsActivePort for chrome ... ENOENT`). Live UI rendering and TypeScript/HTTP integration are verified via `tsc -b`, `vite build`, `oxlint`, `pytest`, and live `uvicorn` + `vite preview` HTTP/CORS probing. Interactive Chrome visual inspection remains recommended once a local browser session is opened.

---

## 12. Security & Secret Handling

- No tokens or `.env` secrets are read or returned by the prediction, repository, health, or metrics endpoints.
- Local server filesystem paths (`artifact_path`) are stripped in `metrics_service.py` before returning metrics payloads to the frontend.
- Runtime prediction history files (`backend/storage/*.jsonl`) and frontend `.env` files are gitignored.

---

## 13. How to Run Locally

1. **Start the Backend API** (from `backend/`):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Configure and Start the Frontend** (from `frontend/`):
   - Copy `frontend/.env.example` to `frontend/.env` (`VITE_API_BASE_URL=http://127.0.0.1:8000`).
   - Run development server (`pnpm run dev`) or production build preview (`pnpm run build` then `pnpm run preview`).

---

## 14. Known Limitations & MVP Scope

1. **Single Indexed Repository MVP:** Prediction endpoints operate on the cloned and indexed `fastapi/fastapi` repository rather than cloning arbitrary remote Git URLs on demand inside HTTP request handlers.
2. **Uncalibrated Model Probabilities:** Random Forest vote fractions are returned uncalibrated (`probability_calibrated: false`).
3. **Commit-Level Granularity Only:** `file_risk_model_supported` is `false`; file-level probabilities are intentionally not fabricated.
4. **Demo Dependency Graph Page:** `DependencyGraphPage.tsx` remains labeled as static demo content without a live backend dependency-graph service.
5. **Unverified Live Chrome DOM Interaction:** Automated Chrome DevTools rendering could not run due to missing `DevToolsActivePort` on the host machine.

---

## 15. Recommended Next Phase

- Verify interactive browser flows manually in Chrome/Edge against running `uvicorn` (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173`).
- Optionally add async background repository cloning/indexing workers to support multi-repository onboarding beyond `fastapi/fastapi`.
- Optionally add probability calibration (e.g., isotonic/Platt scaling) and multi-commit batch analysis scheduling if required for production deployment.
