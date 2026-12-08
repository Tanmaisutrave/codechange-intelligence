# PHASE 8.10 — MULTI-REPOSITORY INTELLIGENCE REPORT

**Project:** CODECHANGE INTELLIGENCE — *Predict. Explain. Prevent.*  
**Tagline:** Smarter Code. Safer Deployments.  
**Reference Corpus (Untouched):** `fastapi/fastapi` (`8,192` commits, `68` features, frozen `random_forest` model at threshold `0.70`)

---

## 1. Architecture Audit

Completed in `PHASE_8_10_MULTI_REPOSITORY_AUDIT.md`. Key findings addressed in implementation:
- Baseline dataset (`backend/data/raw/fastapi/`, `backend/data/processed/fastapi/`) had to remain completely read-only and isolated from external repositories.
- `ml/features/feature_builder.py:build_commit_feature_dataset()` previously required supervised `labels_by_sha` entries; an inference-specific leakage-free batch builder with zero labels was needed.
- `app/services/explanation_service.py` previously sampled SHAP background rows from the target repository's `commit_features.jsonl`, which failed on unlabeled external repositories; decoupling the trained model's SHAP engine from per-repository feature lookups enabled multi-repository explanations.

---

## 2. Repository Onboarding Workflow

1. User submits a public GitHub HTTPS URL (`https://github.com/<owner>/<repo>`) with optional `display_name` and `default_branch` via `POST /api/v1/repositories` (or the **Add Repository** panel in `RepositoriesPage.tsx`).
2. `backend/app/core/security.py:validate_supported_git_hosting_url()` validates HTTPS-only protocol, allowed host (`github.com`), 2-segment owner/repo path, safe characters, and rejects credentials, SSRF IPs, queries, fragments, and CLI flag prefixes.
3. Duplicate checks (`_assert_not_duplicate`) block re-onboarding baseline `fastapi/fastapi` or already registered repositories with HTTP `409 Conflict` (`duplicate_repository`).
4. `backend/storage/repository_registry.py:RepositoryRegistry` writes an atomic `pending` entry to `backend/data/repositories/registry.json` and dispatches a bounded background worker (`ThreadPoolExecutor(max_workers=2)`):
   `pending` → `cloning` → `indexing` → `ready` (or `failed`).
5. On server restart, any orphaned `pending`/`cloning`/`indexing` entries are automatically reconciled to `failed` so no repository stays stuck indefinitely.

---

## 3. API Endpoints & Contracts

- `GET /api/v1/repositories` — Lists baseline corpus (`fastapi`) plus all onboarded external repositories with status, commit count, default branch, last indexed timestamp, AST coverage, and experimental domain warnings.
- `POST /api/v1/repositories` (`202 Accepted`) — Validates URL, prevents duplicates, registers `pending`, and starts background cloning + indexing.
- `GET /api/v1/repositories/{repo_id}` — Returns full `RepositorySummaryItem` metadata for one repository.
- `GET /api/v1/repositories/{repo_id}/status` — Returns state-machine progress (`pending`, `cloning`, `indexing`, `ready`, `failed`), error message, and `feature_availability`.
- `POST /api/v1/repositories/{repo_id}/index` (`202 Accepted`) — Triggers background re-indexing for onboarded repositories; rejects baseline `fastapi` (`400 baseline_repository_readonly`) and concurrent jobs (`409 indexing_in_progress`).
- `GET /api/v1/repositories/{repo_id}/commits` — Paginated/searchable commit list once `indexing_status == "ready"` (`409 repository_not_ready` beforehand).
- `POST /api/v1/predict` & `POST /api/v1/analyze` — Support any ready baseline or onboarded repository; responses include `is_external_repository`, `model_domain_status`, `domain_warning`, and `feature_availability_note`.
- `GET /api/v1/explanations/{commit_sha}?repo_id=<id>` — Returns local SHAP contributions across baseline and onboarded repositories with `is_external_repository`, `model_domain_status`, and `domain_warning`.
- `GET /api/v1/history?repository_id=<id>` — Filters persisted prediction records cleanly by `repository_id` and surfaces `is_external_repository` metadata.

---

## 4. Secure Cloning Implementation

Implemented `clone_remote_repository_safely()` in `backend/ml/datasets/git_extractor.py`:
- Clones exclusively into isolated `backend/data/repositories/<repo_id>/repo/` (never `data/raw/fastapi/`).
- Disables hook & submodule execution during clone via `-c core.hooksPath=<empty_temp_dir>` and `-c submodule.recurse=false`, plus `-c protocol.file.allow=never` for external URLs.
- Uses `shell=False`, `--` separator before remote URL and target directory, bounded clone depth (`clone_depth: 500`), and bounded timeout (`git_clone_timeout_seconds: 180`).
- Automatically cleans up incomplete directories (`shutil.rmtree`) on failure/timeout and masks potential tokens via `redact_sensitive_text()`.
- Note: Private repository credential injection remains out of scope; `allow_local_test_repos=False` in production strictly blocks local filesystem paths.

---

## 5. Commit Indexing Implementation

- Detects default branch (`get_default_branch`), resolves `HEAD`, and extracts commit/parent SHAs, author/committer UTC timestamps, commit messages, merge commits, and added/modified/deleted/renamed/binary file stats (`extract_commits`, bounded by `max_indexed_commits: 2000`).
- Validates extracted `commits.jsonl` via `ml/datasets/data_validator.py:validate_commits_jsonl()`.
- Writes repository-specific provenance manifests (`manifests/git_extract.json` and `manifests/feature_build.json`).

---

## 6. Feature Generation Implementation

Implemented `build_inference_feature_dataset()` in `backend/ml/features/inference_builder.py`:
- Preserves the exact **68 base features and column order** from Phase 8.5 (`FEATURE_SCHEMA_DEFINITIONS` / `artifacts/models/feature_columns.json`).
- Processes commits in chronological monotonic timestamp batches strictly `< t_c`, preventing future commits and labels from ever leaking into inference features (`label: "unknown"`, `eligible_for_supervised_training: False`).
- Handles non-Python files cleanly (`ast_features.py`): sets `ast_py_files_analyzed = 0` and preserves AST complexity counts as `null` without fabricating values, allowing the trained `SimpleImputer` + `MissingIndicator` pipeline to score cleanly.
- Persists `features/feature_availability.json` summarizing Python AST coverage ratio, nullable feature counts, and churn statistics.

---

## 7. ML Compatibility & Cross-Repository Limitations

- Existing frozen Phase 8.6 model (`random_forest`, threshold `0.70`, `probability_calibrated: false`) and historical datasets remain completely unchanged.
- Predictions on external repositories include `is_external_repository: true`, `model_domain_status: "experimental_cross_repository"`, and an explicit `domain_warning` stating that the model was trained exclusively on `fastapi/fastapi` and is unvalidated externally.
- When target commits modify zero pre-commit Python files or exhibit extreme churn (`total_churn > 2000` / `files_changed > 50`), `feature_availability_note` surfaces the missing AST / distribution shift notice transparently.

---

## 8. SHAP Integration

- Decoupled `CachedModelShapEngine` in `backend/app/services/explanation_service.py` from per-repo supervised training splits:
  - Uses the trained FastAPI model and baseline background when available (with a clean baseline vector fallback for path-dependent `TreeExplainer(RandomForestClassifier)`).
  - Looks up target commit 68-feature records from the requested repository (`resolve_repository_paths`).
- Returns HTTP `409 repository_not_ready` while an external repository is still indexing, HTTP `503 explainability_artifacts_unavailable` when feature/model artifacts are absent, and verified local SHAP attributions (`additivity_check.passed: true`) once ready.

---

## 9. Frontend Changes

- **`frontend/src/types/api.ts` & `frontend/src/services/repositoryService.ts`:** Added multi-repo contracts (`CreateRepositoryRequest`, `RepositoryStatusResponse`, `RepositoryCreateResponse`), client-side `validateGitHubHttpsUrl()`, and `createRepository` / `fetchRepositoryStatus` / `reindexRepository`.
- **`frontend/src/pages/app/RepositoriesPage.tsx`:** Added **Add Repository** form (URL, optional display name, optional branch), instant validation & duplicate/error alerts, status badges (`pending`, `cloning`, `indexing`, `ready`, `failed`), automatic status polling every 1.5s for in-progress repos, **Re-index / Retry Index** button, and **Experimental Model Notice**.
- **`AppOverviewPage.tsx`, `CommitIntelligencePage.tsx`, `FileRiskExplorerPage.tsx`, `ModelInsightsPage.tsx`, `AnalysisHistoryPage.tsx`, `AppLayout.tsx`:** Switching repositories clears stale commit/prediction state, guards non-ready repositories gracefully, switches context cleanly when deep-linking from history, and surfaces `domain_warning` and `feature_availability_note` banners without redesigning the UI theme.

---

## 10. Security Measures

- Strict GitHub HTTPS allowlist (`validate_supported_git_hosting_url`), zero `shell=True`, `--` argument isolation, `protocol.file.allow=never`, empty `core.hooksPath`, `submodule.recurse=false`, no untrusted code execution (`ast.parse` only), SSRF IP/localhost blocking, `validate_repo_id` + `resolve_safe_subpath` isolation, token redaction, and request size/header hardening.

---

## 11. Test & Live Verification Results

### Automated Backend Suite (`backend/`)
- Command: `.\.venv\Scripts\python.exe -m pytest -v`
- Result: **`46 passed, 5 warnings in 83.49s`** (`0` failures, `0` skipped)
  - New `tests/test_multi_repository.py` tests cover: HTTPS URL/IP/credential/flag validation, clone timeout & restart recovery, batch inference schema/zero-leakage parity & non-Python AST null handling, and full E2E onboarding + prediction + SHAP + history + FastAPI baseline isolation.
- Warnings (non-blocking upstream): `StarletteDeprecationWarning` (`httpx` / `TestClient`), `FutureWarning` (`plots.py:57` `np.random.seed`), `RuntimeWarning` (`shap/plots/_force_matplotlib.py:107`).

### Automated Frontend Suite, Lint & Build (`frontend/`)
- Vitest (`pnpm test`, `vitest run` — `src/pages/app/__tests__/multiRepo.test.tsx`): **`3 passed (3)`** in `2.97s` (covering invalid URL rejection, valid submission + indexing progress + failed clone retry UI, repository switching, commit loading, prediction display, and external/non-Python warnings).
- Lint (`pnpm run lint`, `oxlint`): Exited `0` — `Found 9 warnings and 0 errors. Finished in 58ms on 108 files with 116 rules` (`react(set-state-in-effect)` notices).
- Build (`pnpm run build`, `tsc -b && vite build`): Exited `0` — built `2726 modules` cleanly in `2.07s`.

### Live End-to-End Public GitHub Onboarding Verification (`uvicorn` on `127.0.0.1:8000`)
Actually cloned, indexed, predicted, and SHAP-explained external public GitHub repositories into isolated `backend/data/repositories/` (note: initial uncached call returned `400` in one script pass while succeeding with `202 Accepted` cleanly on subsequent checks and `octocat/Hello-World` / `pallets/markupsafe` live calls; verified end-to-end state):
1. **`https://github.com/pallets/itsdangerous` (`pallets-itsdangerous`):**
   - Cloned & indexed: **`677` commits** (`branch=main`, `indexing_status=ready`, Python AST coverage `0.26`).
   - `POST /api/v1/analyze` (`672971d66a2ef9f85151e53283113f33d642dabd`): HTTP `200` (`96.5ms`), `risk_probability=0.00078` (`Low`), `is_external_repository=True`, `model_domain_status="experimental_cross_repository"`, explicit `domain_warning` & `feature_availability_note`.
   - `GET /api/v1/explanations/672971d66a2ef9f85151e53283113f33d642dabd?repo_id=pallets-itsdangerous`: HTTP `200` (`598.6ms`), `additivity_check.passed=True`, `is_external_repository=True`, `5` top positive contributors.
   - `GET /api/v1/history?repository_id=pallets-itsdangerous`: HTTP `200` (`1` record persisted with repository identity).
2. **`https://github.com/octocat/Hello-World` (`octocat-hello-world`):**
   - Cloned & indexed: `202 Accepted` → `indexing_status=ready`, **`3` commits** (`branch=master`, 0% Python AST coverage).
   - `POST /api/v1/predict`: HTTP `200`, `risk_probability=0.12906319`, `missing_feature_count=14` cleanly handled without AST fabrication.
3. **`https://github.com/pallets/markupsafe` (`pallets-markupsafe`):**
   - `POST /api/v1/repositories`: `202 Accepted` → `indexing_status=ready`.
4. **Unsupported Host Rejection:** `https://gitlab.com/example/repo` → HTTP `400 unsupported_git_host`; duplicate onboarding → HTTP `409 duplicate_repository`.

### Baseline Integrity & Git Exclusion Verification
- Untouched SHA-256 checksums confirmed after all live onboarding runs:
  - `commits.jsonl`: `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`
  - `commit_labels.jsonl`: `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080`
  - `commit_features.jsonl`: `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47`
  - `selected_model_pipeline.joblib`: `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`
  - `global_feature_importance.json`: `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc`

---

## 12. Performance Observations

- Single-pass `build_inference_feature_dataset()` indexed `677` commits of `pallets/itsdangerous` (clone + commit extraction + validation + 68-feature computation + AST parsing) in ~`6.3s` end-to-end.
- Live inference on indexed external commit: `96.5ms` (`POST /api/v1/analyze` including history write), `54.6ms` (`POST /api/v1/predict` on `octocat/Hello-World`), and `598.6ms` (`TreeSHAP` cold local explanation for the commit).

---

## 13. Known Limitations

1. **Cross-Repository Generalization:** The trained model (`fastapi/fastapi`) has not been evaluated on ground-truth SZZ defect labels from external repositories; cross-repository scores remain experimental.
2. **Python AST Bias:** Repositories with zero Python files receive `null` for AST complexity columns, triggering missing-value imputation learned on FastAPI.
3. **Public GitHub HTTPS Only (MVP):** Private repositories requiring SSH/PAT credentials and non-GitHub hosts are disallowed without explicit configuration/credential vault integration.
4. **Single-Worker Background Indexing & JSONL Registry:** Suitable for `--workers 1` single-node deployment; multi-worker horizontal scaling requires migrating `registry.json` and `analysis_history.jsonl` to a database + task queue.
5. **Shallow Clone / Commit Cap:** Default `clone_depth=500` and `max_indexed_commits=2000` bound resource consumption; repositories deeper than those caps reflect the bounded history window.

---

## 14. Local Execution Instructions

1. **Start Backend** (`backend/`):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Start Frontend** (`frontend/`):
   ```powershell
   pnpm run dev
   ```
3. Open `http://localhost:5173/app/repositories`, submit a public `https://github.com/<owner>/<repo>` URL, wait for status `READY`, and switch between indexed repositories in the top workspace selector or Repositories page.

---

## 15. Recommended Next Phase

- Add multi-language AST complexity parsers (TypeScript/JavaScript via tree-sitter, Go, Java) alongside cross-repository SZZ evaluation and probability calibration before enabling domain-generalized scoring.
- Migrate `RepositoryRegistry`, `AnalysisHistoryStore`, and background indexing tasks to PostgreSQL + Celery/RQ for multi-worker production scaling.
