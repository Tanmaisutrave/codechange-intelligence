# PHASE 8.14 — Final System Validation, Reliability & Deployment Readiness Audit

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Tagline:** Smarter Code. Safer Deployments.  
**Audit Date:** 2026-12-08  
**Scope:** Step 1 Full Project Audit only (zero code, model, dataset, configuration, or dependency modifications performed).

---

## 1. Production Integrity Verification (7 Baseline SHA-256 Checkpoints)

Verified directly on disk via `ml.datasets.provenance.compute_sha256` against [baseline_integrity_verification.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/reports/baseline_integrity_verification.json) (`SHA_MISMATCHES: []`, `VERIFIED_COUNT: 7`):

| Baseline File (`backend/...`) | Verified SHA-256 Digest | Match |
|---|---|---|
| `artifacts/models/feature_columns.json` | `ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167` | Yes |
| `artifacts/models/model_metadata.json` | `f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c` | Yes |
| `artifacts/models/selected_model_pipeline.joblib` | `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f` | Yes |
| `artifacts/explainability/global_feature_importance.json` | `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc` | Yes |
| `data/raw/fastapi/commits.jsonl` | `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3` | Yes |
| `data/processed/fastapi/commit_labels.jsonl` | `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080` | Yes |
| `data/processed/fastapi/features/commit_features.jsonl` | `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47` | Yes |

- Production boundary status confirmed in [prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/prediction_service.py), [model_metadata.json](file:///d:/ML/ML%20Project-01/backend/artifacts/models/model_metadata.json), and [experimental_registry.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/experimental_registry.json):
  - Production model: `baseline_v1_68` (`random_forest`, `68` base features / `83` preprocessed inputs, threshold `0.70`, `probability_calibrated = false`).
  - Experimental models isolated strictly under `backend/artifacts/experiments/phase_8_{11,12,13}/` with `auto_promote_experimental = false` and `is_production_default = false`.

---

## 2. Components Audited (13 Audit Areas)

1. **ML Model Reliability, Calibration & Thresholds:** [pipeline.py](file:///d:/ML/ML%20Project-01/backend/ml/training/pipeline.py), [threshold_selector.py](file:///d:/ML/ML%20Project-01/backend/ml/evaluation/threshold_selector.py), [model_metadata.json](file:///d:/ML/ML%20Project-01/backend/artifacts/models/model_metadata.json), [prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/prediction_service.py).
2. **Cross-Repo & Cross-Language Generalization:** [phase812_experiments.py](file:///d:/ML/ML%20Project-01/backend/app/ml/phase812_experiments.py), [run_phase813_evaluation.py](file:///d:/ML/ML%20Project-01/backend/scripts/run_phase813_evaluation.py), [experimental_registry.py](file:///d:/ML/ML%20Project-01/backend/storage/experimental_registry.py), [metrics_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/metrics_service.py).
3. **Data Leakage & Evaluation Methodology:** [inference_builder.py](file:///d:/ML/ML%20Project-01/backend/ml/features/inference_builder.py), [multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py), [feature_quality_summary.json](file:///d:/ML/ML%20Project-01/backend/data/processed/fastapi/features/feature_quality_summary.json).
4. **SZZ Labeling & 180-Day Window:** [szz_labeler.py](file:///d:/ML/ML%20Project-01/backend/ml/labeling/szz_labeler.py), [label_generator.py](file:///d:/ML/ML%20Project-01/backend/ml/labeling/label_generator.py).
5. **API Security, Validation & Error Handling:** [main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py), [config.py](file:///d:/ML/ML%20Project-01/backend/app/core/config.py), [security.py](file:///d:/ML/ML%20Project-01/backend/app/core/security.py), [exceptions.py](file:///d:/ML/ML%20Project-01/backend/app/core/exceptions.py), [health.py](file:///d:/ML/ML%20Project-01/backend/app/api/health.py), [status.py](file:///d:/ML/ML%20Project-01/backend/app/api/status.py), [repositories.py](file:///d:/ML/ML%20Project-01/backend/app/api/repositories.py), [prediction.py](file:///d:/ML/ML%20Project-01/backend/app/api/prediction.py), [experimental.py](file:///d:/ML/ML%20Project-01/backend/app/api/experimental.py), [explanations.py](file:///d:/ML/ML%20Project-01/backend/app/api/explanations.py).
6. **Repository Cloning Security & Limits:** [repository_onboarding_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/repository_onboarding_service.py), [git_extractor.py](file:///d:/ML/ML%20Project-01/backend/ml/datasets/git_extractor.py).
7. **Frontend Production & Experimental Workflows:** [App.tsx](file:///d:/ML/ML%20Project-01/frontend/src/App.tsx), [apiClient.ts](file:///d:/ML/ML%20Project-01/frontend/src/services/apiClient.ts), [AppOverviewPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/AppOverviewPage.tsx), [RepositoriesPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/RepositoriesPage.tsx), [CommitIntelligencePage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/CommitIntelligencePage.tsx), [ExperimentalInferencePanel.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/ExperimentalInferencePanel.tsx), [FileRiskExplorerPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/FileRiskExplorerPage.tsx), [DependencyGraphPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/DependencyGraphPage.tsx), [ModelInsightsPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/ModelInsightsPage.tsx), [CrossLanguageRobustnessSection.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/CrossLanguageRobustnessSection.tsx).
8. **Test Coverage:** `backend/tests/*` (`69` passing pytest tests verified in Phase 8.13) and `frontend/src/pages/app/__tests__/*` (`4` files, `10` tests passing).
9. **Performance, Concurrency & Memory:** Cache locking in [prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/prediction_service.py), [explanation_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/explanation_service.py), [experimental_prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/experimental_prediction_service.py), [multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py), [history_store.py](file:///d:/ML/ML%20Project-01/backend/storage/history_store.py), [ts_js_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/ts_js_parser.py).
10. **Docker & Deployment Config:** [backend/Dockerfile](file:///d:/ML/ML%20Project-01/backend/Dockerfile), [frontend/Dockerfile](file:///d:/ML/ML%20Project-01/frontend/Dockerfile), [docker-compose.yml](file:///d:/ML/ML%20Project-01/docker-compose.yml), [nginx.conf](file:///d:/ML/ML%20Project-01/frontend/nginx.conf), [backend/.dockerignore](file:///d:/ML/ML%20Project-01/backend/.dockerignore), `frontend/.dockerignore`.
11. **Logging, Monitoring & Error Tracking:** [main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py), [exceptions.py](file:///d:/ML/ML%20Project-01/backend/app/core/exceptions.py), [health.py](file:///d:/ML/ML%20Project-01/backend/app/api/health.py), [App.tsx](file:///d:/ML/ML%20Project-01/frontend/src/App.tsx).
12. **Documentation & Reproducibility:** [README.md](file:///d:/ML/ML%20Project-01/README.md), [backend/.env.example](file:///d:/ML/ML%20Project-01/backend/.env.example), [frontend/.env.example](file:///d:/ML/ML%20Project-01/frontend/.env.example), [requirements.txt](file:///d:/ML/ML%20Project-01/backend/requirements.txt).
13. **Git Hygiene & Secrets:** `.gitignore`, [backend/.gitignore](file:///d:/ML/ML%20Project-01/backend/.gitignore), `git ls-files` audit (`288` tracked files, zero tracked `.env`, `.jsonl`, or `.joblib` artifacts).

---

## 3. Existing Strengths

- **Strict Temporal & Leakage Safeguards:** Chronological 70/15/15 splitting, strict `< t_c` history filtering (`author_timestamp_epoch < target_epoch`), post-fix SZZ confirmation blocking, zero-fabrication `None` -> `NaN` preservation with `MissingIndicator`, and 180-day minimum observation window rejecting immature commits as `"unknown"` ([label_generator.py](file:///d:/ML/ML%20Project-01/backend/ml/labeling/label_generator.py)). `feature_quality_summary.json` confirms `0` errors and `leakage_checks_passed: true` on `8,192` FastAPI commits.
- **Solid Core Security Hygiene:** Strong `validate_repo_id()`, `resolve_safe_subpath()` path-traversal checks, `validate_commit_sha()`, `parse_cors_origins()` wildcard rejection, `1 MiB` request size enforcement, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, token redaction (`redact_sensitive_text`), and SHA-256 verification before loading experimental `.joblib` artifacts.
- **Honest Calibration & Domain Disclosure:** Production API explicitly returns `probability_calibrated: false`, `calibration_note`, `domain_warning`, and `file_risk_model_supported: false` rather than fabricating calibrated guarantees or per-file ML probabilities.
- **Multi-Stage Containers & Non-Root Users:** Both `backend/Dockerfile` (`appuser`, UID `10001`) and `frontend/Dockerfile` (`nginx`) already implement multi-stage builds, non-root execution, and `/ready` / `/` health checks.
- **Clean Git Hygiene:** `backend/.env`, `backend/.venv/`, `backend/data/`, `backend/artifacts/`, and `backend/storage/*.jsonl` are properly ignored and untracked (`git status` clean).

---

## 4. Critical Issues & Deployment Blockers

### C1 — `backend/Dockerfile` Missing Required `storage/` Modules (Startup Crash) [Deployment Blocker]
- **Evidence:** [backend/Dockerfile](file:///d:/ML/ML%20Project-01/backend/Dockerfile#L39-L40) only copies:
  - `COPY storage/__init__.py ./storage/__init__.py`
  - `COPY storage/history_store.py ./storage/history_store.py`
- **Impact:** [main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py#L9-L12) imports `repositories` and `experimental` routers, which unconditionally import `storage.repository_registry` and `storage.experimental_registry`. Building and starting the backend Docker image immediately crashes with `ModuleNotFoundError: No module named 'storage.repository_registry'`.

### C2 — `docker-compose.yml` Mounts `/app/data` Read-Only (`:ro`), Breaking Multi-Repo Onboarding [Deployment Blocker]
- **Evidence:** [docker-compose.yml](file:///d:/ML/ML%20Project-01/docker-compose.yml#L23) mounts `./backend/data:/app/data:ro`.
- **Impact:** [repository_onboarding_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/repository_onboarding_service.py#L144-L230) writes cloned repos, `commits.jsonl`, `commit_features.jsonl`, manifests, and `repositories/registry.json` under `DATA_DIR` (`/app/data`). Every `POST /api/v1/repositories` or `POST /api/v1/repositories/{id}/index` request fails inside Docker Compose with `Read-only file system` / `OSError`.

### C3 — `TypeScriptJavaScriptParser` Broken Inside Backend Docker Container (`parser_unavailable`) [Deployment Blocker for Containerized JS/TS AST]
- **Evidence:** [ts_js_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/ts_js_parser.py#L19-L29) resolves `_REPO_ROOT = Path(__file__).resolve().parents[4]` looking for `frontend/node_modules/.pnpm/rolldown@*` and invokes `shutil.which("node")`.
- **Impact:** Inside `backend/Dockerfile` (`python:3.12-slim`), Node.js is absent, `frontend/node_modules` is not copied into the backend image, and `parents[4]` from `/app/app/ml/language_parsers/ts_js_parser.py` exceeds `/app`. While Java & Go tree-sitter parsers work cleanly in Python, all JS/TS structural parsing in Docker silently falls back to `parser_unavailable` under `lang_aware_v1`.

### C4 — `/api/v1/status` Endpoint Returns Hardcoded Stale Phase 8.2 Status (`ml_model_status="not_trained"`)
- **Evidence:** [status.py](file:///d:/ML/ML%20Project-01/backend/app/api/status.py#L31-L41) hardcodes `status="phase_8_2_data_pipeline"` and `ml_model_status="not_trained"`.
- **Impact:** Contradicts `/api/v1/health` and `/ready` (`model_loaded: true`), misleading operators or automated deployment probes querying `/api/v1/status`.

---

## 5. High-Priority Issues

1. **H1 — No Authentication / Rate-Limiting / Disk Quotas on Expensive Onboarding & Inference Endpoints:**
   - [repositories.py](file:///d:/ML/ML%20Project-01/backend/app/api/repositories.py) (`POST /repositories`, `POST /repositories/{id}/index`), [experimental.py](file:///d:/ML/ML%20Project-01/backend/app/api/experimental.py), and [explanations.py](file:///d:/ML/ML%20Project-01/backend/app/api/explanations.py) enforce no API key/bearer option (for Internet-facing deployments), no rate limiter, no GitHub API size preflight check, and no `MAX_REPOSITORIES` / `DATA_DIR` disk quota before cloning.
2. **H2 — Experimental Inference Reloads `.joblib` and Rebuilds Trackers Under Global Lock on Every Call:**
   - [multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py#L288) calls `joblib.load(artifact_path)` on every request, and `build_multi_language_inference_features` replays full prior history under global `_EXP_PRED_LOCK` ([experimental_prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/experimental_prediction_service.py#L103-L116)), creating unnecessary disk I/O and thread serialization under load.
3. **H3 — `nginx.conf` Security Headers Dropped on `/` and `/assets/` Locations:**
   - [nginx.conf](file:///d:/ML/ML%20Project-01/frontend/nginx.conf#L43-L52) adds `Cache-Control` headers inside `location /assets/` and `location /`. In NGINX, child-block `add_header` directives override server-block `add_header` directives (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), omitting those security headers on frontend HTML and JS assets.
4. **H4 — Git Clone Hardening Missing Redirect & Symlink Safeguards + Shallow History Truncation Mismatch:**
   - [git_extractor.py](file:///d:/ML/ML%20Project-01/backend/ml/datasets/git_extractor.py) omits `-c http.followRedirects=false` (important if `ALLOWED_GIT_HOSTS` is expanded beyond `github.com`) and `-c core.symlinks=false`. Additionally, `Settings.clone_depth=500` truncates git history at 500 commits while `Settings.max_indexed_commits=2000`, silently creating a depth cap mismatch.
5. **H5 — Unpinned ML Dependency Versions in `backend/requirements.txt`:**
   - [model_metadata.json](file:///d:/ML/ML%20Project-01/backend/artifacts/models/model_metadata.json#L34-L41) was trained with `scikit-learn==1.9.1`, `numpy==2.5.5`, `joblib==1.6.0`, whereas [requirements.txt](file:///d:/ML/ML%20Project-01/backend/requirements.txt) allows wide ranges (`>=1.5.0,<2.0.0`), risking `joblib.load()` unpickling breakage in future fresh builds.
6. **H6 — Severely Outdated Root `README.md`:**
   - [README.md](file:///d:/ML/ML%20Project-01/README.md#L8) still claims `"No backend service... or trained ML inference pipeline is connected yet"`, omits Phase 8.6–8.13 architecture, Docker deployment steps, backend/frontend test commands, and environment variable documentation.

---

## 6. Medium-Priority Issues

1. **M1 — `AnalysisHistoryStore.list_records()` Full-File JSONL Scan (`storage/history_store.py`):** Reads the entire `analysis_history.jsonl` linearly under `_STORE_LOCK` on every `/history` query; single-process locking limits horizontal/multi-worker scaling unless documented clearly or bounded/paginated cleanly.
2. **M2 — Incomplete `backend/.env.example`:** Missing `GIT_CLONE_TIMEOUT_SECONDS`, `CLONE_DEPTH`, `MAX_INDEXED_COMMITS`, `ALLOWED_GIT_HOSTS`, and `ALLOW_LOCAL_TEST_REPOS` documented in [config.py](file:///d:/ML/ML%20Project-01/backend/app/core/config.py#L34-L38).
3. **M3 — Observability & Request Correlation Gaps:** [main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py#L115-L130) logs unstructured text without `X-Request-ID` correlation or structured JSON log formatting; `RouteErrorBoundary.componentDidCatch` in [App.tsx](file:///d:/ML/ML%20Project-01/frontend/src/App.tsx#L59-L61) swallows client errors without diagnostic reporting.
4. **M4 — Known Production & Experimental Model Constraints (Honest Documentation Required):**
   - Production `baseline_v1_68` RF had `4` positives in FastAPI validation (`test Recall = 0.0741` at `0.70`) and collapses cross-language (`0.0` Recall on TypeScript `hono` & Go `echo`).
   - Experimental Phase 8.13 models (`2eae1593...` / `7e0587eb...`) recover cross-language discrimination (`0.2799` / `0.2883` LORO PR-AUC) but remain `uncalibrated`.
5. **M5 — Test Warnings & Missing CI/Container Checks:** Backend `pytest` emits `5` deprecation/shap warnings; `oxlint` emits `11` React `set-state-in-effect` warnings; `ModelInsightsPage` renders Phase 8.12 (`GET /api/v1/metrics/cross-language`) but does not yet surface Phase 8.13 Java/Go 5-repo LORO metrics; no CI workflow or Docker build smoke test exists.

---

## 7. Missing Features (Post-MVP / Non-Blocking)

1. **Local TreeSHAP Explanations for Experimental Multi-Language Models** (`POST /api/v1/experimental/predict` returns feature coverage & scores without SHAP attributions).
2. **Live Backend AST Dependency Graph Endpoint** ([DependencyGraphPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/DependencyGraphPage.tsx) currently displays clearly badged illustrative demo dependency data via `<DemoDataNotice />`).
3. **GitHub Actions CI Workflow** (`.github/workflows/ci.yml` for automated pytest, vitest, oxlint, tsc/vite build, and Docker build validation).
4. **Post-Hoc Multi-Language Probability Calibration** (multi-language cohort validation calibration without degrading minority precision).

---

## 8. Exact Files Requiring Changes (When Approved)

| Priority | Exact File(s) | Planned Remediation |
|---|---|---|
| **C1** | [backend/Dockerfile](file:///d:/ML/ML%20Project-01/backend/Dockerfile) | `COPY storage/ ./storage/` (including `repository_registry.py` and `experimental_registry.py`), ensure writable `data/` and `storage/` dirs; align Node/rolldown or explicit JS/TS parser status. |
| **C2** | [docker-compose.yml](file:///d:/ML/ML%20Project-01/docker-compose.yml) | Replace `./backend/data:/app/data:ro` with RW mount (or sub-volumes keeping baseline/eval data read-only while allowing `repositories/`, `raw/`, `processed/`, `manifests/` writes) and expose `env_file` / safe env defaults cleanly. |
| **C3** | [ts_js_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/ts_js_parser.py), [backend/Dockerfile](file:///d:/ML/ML%20Project-01/backend/Dockerfile) | Support configurable `TS_PARSER_MODULE_PATH` / standalone runtime or install minimal Node + `rolldown` in backend Docker stage (or explicitly check/document capability). |
| **C4** | [status.py](file:///d:/ML/ML%20Project-01/backend/app/api/status.py), [tests/test_api.py](file:///d:/ML/ML%20Project-01/backend/tests/test_api.py) | Reflect real live `model_loaded` / pipeline status instead of hardcoded `phase_8_2_data_pipeline` and `not_trained`. |
| **H1–H4** | [config.py](file:///d:/ML/ML%20Project-01/backend/app/core/config.py), [security.py](file:///d:/ML/ML%20Project-01/backend/app/core/security.py), [git_extractor.py](file:///d:/ML/ML%20Project-01/backend/ml/datasets/git_extractor.py), [repository_onboarding_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/repository_onboarding_service.py), [multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py), [nginx.conf](file:///d:/ML/ML%20Project-01/frontend/nginx.conf) | Add optional API key/rate-limit/disk-quota guardrails, cache verified experimental `.joblib` pipelines, add `http.followRedirects=false` & `core.symlinks=false` on git clone, preserve NGINX security headers inside `location` blocks. |
| **H5–H6, M1–M5** | [requirements.txt](file:///d:/ML/ML%20Project-01/backend/requirements.txt), [backend/.env.example](file:///d:/ML/ML%20Project-01/backend/.env.example), [README.md](file:///d:/ML/ML%20Project-01/README.md), [main.py](file:///d:/ML/ML%20Project-01/backend/app/main.py), [history_store.py](file:///d:/ML/ML%20Project-01/backend/storage/history_store.py), [ModelInsightsPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/ModelInsightsPage.tsx), backend/frontend tests | Narrow/pin core ML runtime versions, add `X-Request-ID` middleware header, bound/tail history reads, expose Phase 8.13 summary on UI cleanly, fix lint/test warnings, rewrite `README.md`, and add CI/Docker validation tests. |

---

## 9. Recommended Implementation Order (Awaiting User Approval)

1. **Stage 1 — Fix Container & Startup Deployment Blockers (`C1`, `C2`, `C3`, `C4`):** Fix `backend/Dockerfile`, `docker-compose.yml`, `ts_js_parser.py` path resolution + Node/rolldown strategy, and live `/api/v1/status` telemetry; verify `docker compose build` / startup `/ready` probe.
2. **Stage 2 — Security, Cloning & NGINX Hardening (`H1`, `H3`, `H4`):** Add optional `API_KEY` / rate-limit & repository disk-quota limits, `http.followRedirects=false` + `core.symlinks=false` git hardening, DNS private-IP guard when custom hosts enabled, and fix `frontend/nginx.conf` security headers across all `location` blocks.
3. **Stage 3 — Performance, Concurrency, Logging & Reproducibility (`H2`, `H5`, `M1`, `M2`, `M3`):** Add checksum-verified LRU cache for experimental pipelines (and release lock around independent per-request feature computation), add `X-Request-ID` correlation + optional JSON log formatting, optimize history reads, pin core ML library versions cleanly in `requirements.txt`, and complete `.env.example`.
4. **Stage 4 — UI Polish, Warnings Cleanup, CI & Documentation (`H6`, `M5`):** Expose Phase 8.13 4-language LORO summary on `ModelInsightsPage` (preserving Phase 8.12 + production boundaries), clean up React `set-state-in-effect` warnings (`0` errors, `0` warnings target), rewrite [README.md](file:///d:/ML/ML%20Project-01/README.md), add tests for every hardening change, re-verify full backend + frontend + Docker + all 7 baseline SHA-256 checksums, and write `PHASE_8_14_FINAL_VALIDATION_REPORT.md`.

---

*Audit completed cleanly without modifying any code, models, datasets, configurations, or dependencies. Ready for approval before implementing Stage 1.*
