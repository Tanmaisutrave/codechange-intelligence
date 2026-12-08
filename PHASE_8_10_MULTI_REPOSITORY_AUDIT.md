# PHASE 8.10 — MULTI-REPOSITORY ARCHITECTURE AUDIT

**Project:** CODECHANGE INTELLIGENCE — *Predict. Explain. Prevent.*  
**Audit Date:** 2026-12-08  
**Baseline State:** Phases 8.1–8.9 completed (single indexed baseline corpus: `fastapi/fastapi` under `backend/data/raw/fastapi/` and `backend/data/processed/fastapi/`, frozen `random_forest` pipeline under `backend/artifacts/models/`).

---

## 1. Existing Capabilities Inspected

### Backend Modules
- **`app/core/security.py`:** Validates `repo_id` (`validate_repo_id`), enforces canonical path confinement (`resolve_safe_subpath`), validates SHAs (`validate_commit_sha`), blocks unsafe Git refs (`validate_git_ref_or_range`), validates remote HTTPS URLs against SSRF/loopback/private IPs (`validate_git_remote_url`), validates explicit CORS origins, and masks tokens (`redact_sensitive_text`).
- **`app/services/repository_index_service.py`:** Reads extracted `commits.jsonl`, manifests, and data-quality reports exclusively under `settings.raw_data_dir`, providing $O(1)$ SHA lookups and paginated commit listings.
- **`ml/datasets/git_extractor.py`:** Runs shell-free Git subprocesses with timeouts and `--` separators, preserves commit/parent SHAs, author/committer UTC timestamps, commit messages, merge commits, added/modified/deleted/renamed paths, and binary diff flags.
- **`ml/features/feature_builder.py` & `ml/features/inference_builder.py`:** Computes the exact 68 Phase 8.5 features across 6 groups (`commit`, `developer`, `file_history`, `entropy`, `ast`, `temporal`) with strict `< t_c` timestamp isolation and `None` preservation for non-Python AST blobs (`ast_features.py`).
- **`app/services/prediction_service.py`:** Loads frozen `selected_model_pipeline.joblib` + `feature_columns.json` + `model_metadata.json`, computes commit risk probabilities (`probability_calibrated: false`), maps risk tiers consistent with threshold `0.70`, and persists records via `AnalysisHistoryStore` (`storage/analysis_history.jsonl`).
- **`app/services/explanation_service.py`:** Wraps `ModelShapExplainer` (`TreeExplainer`) using `artifacts/models/` and produces local positive/negative SHAP attributions with additivity verification.

### Frontend Modules
- **`layouts/AppLayout.tsx` & `workspaceContext.ts`:** Loads repositories once via `fetchRepositories()` and passes `selectedRepo`, `setSelectedRepo`, `backendRepositories`, and `refreshRepositories` across workspace routes.
- **`pages/app/RepositoriesPage.tsx`, `CommitIntelligencePage.tsx`, `AppOverviewPage.tsx`:** Wired to backend endpoints (`GET /api/v1/repositories`, `/commits`, `POST /api/v1/analyze`, `/history`, `/metrics`, `/health`), with Loading/Error/Empty states and explicit commit-level scope disclaimers.

---

## 2. Gaps & Missing Capabilities for Multi-Repository Support

1. **No Repository Onboarding & Hosting Allowlist Validation:**
   - No `POST /api/v1/repositories` endpoint exists to accept an HTTPS URL, verify it is a supported Git hosting URL (e.g., `github.com/<owner>/<repo>`), normalize a safe unique `repo_id`, prevent duplicates, or protect the read-only `fastapi` baseline corpus.
2. **No Isolated Storage & Registry for Onboarded Repositories:**
   - Currently `repository_index_service.py` scans only `settings.raw_data_dir` (`fastapi`). Newly onboarded repositories require a separate configured workspace directory (`settings.repositories_dir = data/repositories`) plus a persistent registry (`registry.json`) so `backend/data/raw/fastapi` and `backend/data/processed/fastapi` are never modified or overwritten.
3. **No Repository Acquisition / Indexing State Machine or Background Execution:**
   - Long-running cloning and feature indexing cannot run inside synchronous HTTP handlers without blocking single-worker uvicorn or hitting timeouts. Needs a thread-safe background job runner (`pending -> cloning -> indexing -> ready | failed`), concurrency lock per `repo_id`, bounded clone depth/timeouts/size limits, and status endpoints (`GET /api/v1/repositories/{repo_id}`, `/status`, `POST /api/v1/repositories/{repo_id}/index`).
4. **No Batch Leakage-Free Inference Feature Builder Without Labels:**
   - `feature_builder.py:build_commit_feature_dataset()` raises `KeyError` when `labels_by_sha` entries are absent, whereas `inference_builder.py:build_inference_features_for_commit()` computes a single commit by replaying history. For a newly indexed repository of $N$ commits, we need `build_inference_feature_dataset()` in `inference_builder.py` running one single-pass `< t_c` chronological sweep with zero labels, producing `commit_features.jsonl` and feature availability statistics (Python vs non-Python AST coverage).
5. **SHAP Service Assumes Every Repo Contains Supervised Training Splits:**
   - `explanation_service.py:CachedLocalExplainerState` currently calls `extract_training_background()` on the *target repo's* `commit_features.jsonl`. Newly onboarded repositories have **no SZZ defect labels** (`0`/`1`), which would raise an error if sampled as supervised `y_train`. Fix: initialize `ModelShapExplainer` once from the **trained FastAPI model's training background** (or model tree structure for `RandomForestClassifier`) and evaluate local SHAP vectors on any repository's indexed/computed 68-feature record.
6. **Cross-Repository Domain Warning & Non-Python Feature Reporting:**
   - Existing `PredictionResponse`, `AnalyzeResponse`, `HistoryRecordItem`, and `CommitExplanationResponse` lack explicit domain-validity fields (`is_external_repository`, `model_domain_status`, `domain_warning`, `feature_availability`) warning users when predicting on external or non-Python repositories using the FastAPI-trained model.
7. **Frontend Onboarding UI & Multi-Repo Reactivity:**
   - `RepositoriesPage.tsx` currently lacks an "Add Repository" HTTPS URL form, validation feedback, live indexing status polling (`pending`/`cloning`/`indexing`/`ready`/`failed`), retry action, and external-model warning banners across `AppOverviewPage`, `RepositoriesPage`, `CommitIntelligencePage`, `FileRiskExplorerPage`, and `ModelInsightsPage`.

---

## 3. Proposed Repository Lifecycle & Architecture

### Directory & Storage Strategy
- **Baseline Read-Only Corpus (Untouched):**
  - `backend/data/raw/fastapi/` + `backend/data/processed/fastapi/`
- **Isolated Onboarded Repositories Storage (`settings.repositories_dir` = `backend/data/repositories/`):**
  - `registry.json` — Thread-safe atomic repository metadata & status index.
  - `<repo_id>/repo/` — Secure shallow/bounded clone (`--depth`, no hooks `core.hooksPath=/dev/null` / disabled execution, `file://` protocol disallowed).
  - `<repo_id>/commits.jsonl` — Extracted & validated commits + changed files.
  - `<repo_id>/features/commit_features.jsonl` — Leakage-free 68-feature records + `feature_availability.json` + `feature_schema.json`.
  - `<repo_id>/manifests/git_extract.json` & `feature_build.json` — Provenance manifests.

### Indexing State Machine
`pending` → `cloning` → `indexing` → `ready` (or `failed` with sanitized error message and manual retry via `POST /api/v1/repositories/{repo_id}/index`).
- Per-repository lock prevents duplicate concurrent clones/indexing jobs.
- Executed via bounded single-worker `ThreadPoolExecutor(max_workers=2)` suitable for the existing `--workers 1` ASGI deployment model. On process restart, any leftover `cloning` or `indexing` state in `registry.json` is cleanly reconciled to `failed` ("Interrupted by server restart; retry indexing") so repositories never get stuck permanently in-progress.

### Security & ML Integrity Controls
- **Hosting URL Policy (`validate_supported_git_hosting_url`):** Only `https://github.com/<owner>/<repo>` (or explicitly configured `allowed_git_hosts`) with clean 2-segment owner/repo paths; rejects local paths, `file://`, `ext::`, credentials, localhost, private/link-local IPs, query params, and CLI flags (`-`). (An internal test-only setting `allow_local_test_repos: bool = False` remains disabled in production and enabled only inside unit/integration test fixtures.)
- **Git Hardening:** Uses `--config core.hooksPath=/dev/null` and `-c protocol.file.allow=never` during clone so untrusted repository hooks or local file submodules cannot execute.
- **Zero-Retrain / Schema Preservation:** Uses existing `selected_model_pipeline.joblib` (68 features in `FEATURE_SCHEMA_DEFINITIONS` order). Non-Python files leave Python AST counts as `None` (handled by the trained `SimpleImputer` + `MissingIndicator`) and report explicit `domain_warning` and non-Python / feature-shift diagnostics.
