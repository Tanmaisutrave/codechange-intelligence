# PHASE 8.11 — CROSS-REPOSITORY MODEL VALIDATION & GENERALIZATION AUDIT

**Project:** CODECHANGE INTELLIGENCE — *Predict. Explain. Prevent.*  
**Audit Date:** 2026-12-08  
**Critical Constraint:** Production artifacts in `backend/artifacts/models/` and baseline `fastapi` datasets must remain completely unmodified.

---

## 1. Existing Pipeline & Data Audit

### Production Model & Evaluation Baseline (Phases 8.6–8.7)
- **Production Model:** Random Forest (`n_estimators=300, max_depth=10, min_samples_leaf=5, class_weight="balanced_subsample"`), frozen decision threshold `0.70`, trained strictly on `fastapi/fastapi` (`6,802` training-eligible commits: `4,761` train / `1,021` val / `1,020` test; `1,390` right-censored/ambiguous excluded as `"unknown"`).
- **Candidate Models Saved:** Logistic Regression (`0.65` threshold), Random Forest (`0.70` threshold), XGBoost (`0.90` threshold).
- **Existing Evaluation Module (`ml/evaluation/metrics.py`):** Already computes PR-AUC, ROC-AUC, precision, recall, F1, specificity, FPR, Brier score, confusion matrices, PR curve points, and quantile calibration bin reliability (`mean_abs_bin_error`).
- **Known Baseline Calibration/Variance Caveats:** FastAPI validation split has only `4` positive samples (`1.1%` prevalence on test `27/1020`); probabilities are uncalibrated tree vote proportions under class weighting.

### Dataset Quality & Compatibility Assessment Across Available Repositories

| Repository | Language / License | Commits / Closed Issues / Bug-Labeled Issues | Supervised SZZ Eligibility | Rationale |
|---|---|---|---|---|
| `fastapi/fastapi` (`fastapi`) | Python / MIT | `8,192` commits · `3,564` closed issues · `121` bug issues | **Eligible (Baseline)** | Complete Git history, GitHub issues/PRs, Refined SZZ (`70` pos / `6,732` neg / `1,390` unknown), `68` features built. |
| `encode/httpx` (`httpx`) | Python / BSD-3-Clause | Created `2019-04-04` · `862` closed issues · `98` bug issues | **Eligible (Target — Python HTTP Client)** | Mature >7yr history, permissive license, high bug-label density (`98` closed bug issues), shares Python AST coverage. |
| `pallets/click` (`click`) | Python / BSD-3-Clause | Created `2014-04-24` · `1,754` closed issues · `53` bug issues | **Eligible (Target — Python CLI Library)** | Mature >12yr history, permissive license, strong issue discipline (`53` bug issues), tests domain generalization across Python project styles. |
| `honojs/hono` (`hono`) | TypeScript / MIT | Created `2021-12-14` · `1,620` closed issues · `355` bug issues | **Eligible (Target — TypeScript Web Framework)** | >4yr history (`>1095d`), `355` explicit `bug`-labeled closed issues; directly tests **cross-language transfer** where Python AST features (`ast_py_files_analyzed=0`) are strictly `null`. |
| `trpc/trpc` (`trpc`) | TypeScript / MIT | Created `2020-07-18` · `1,342` closed issues · `102` `🐛 bug` issues | **Backup Candidate** | Eligible if needed; `honojs/hono` preferred first due to 3.5x higher closed bug issue volume (`355` vs `102`) and non-monorepo layout. |
| `pallets/itsdangerous` | Python / BSD-3-Clause | `677` commits · `124` closed issues · `0` `bug`-labeled issues | **Inference-Only (Ineligible)** | Lacks explicit `bug`-labeled provenance (`0` bug issues); excluded from supervised evaluation to avoid forcing heuristic/synthetic labels. |
| `pallets/markupsafe` | Python / BSD-3-Clause | `146` closed issues · `0` `bug`-labeled issues | **Inference-Only (Ineligible)** | Same lack of verified bug-label provenance. |
| `octocat/Hello-World` | Non-Python / Toy | `3` commits | **Inference-Only (Ineligible)** | Insufficient history/labels. |

---

## 2. Defect Labeling & Feature Compatibility Plan

1. **Full Git History Acquisition (`ml/datasets/git_extractor.py`):** Clone full history (`bare=False`, full commits without `--depth 500`) into an isolated evaluation workspace `backend/data/evaluation/<repo_id>/` (keeping `backend/data/raw/fastapi/` and Phase 8.10 inference workspace isolated).
2. **GitHub Issue & PR Acquisition (`app/services/github_acquisition.py`):** Acquire real issues and pull requests with `GITHUB_TOKEN`, persisting separate `issues.jsonl`, `pull_requests.jsonl`, and provenance manifests.
3. **Refined SZZ Labeling (`ml/labeling/szz_labeler.py` & `path_filters.py`):**
   - Identify verified bug fixes strictly from explicit bug-labeled issues/PRs and confirmed fixing commits (never generic keyword messages alone).
   - Apply the same non-production path filters (`docs`, `tests`, `lockfiles`, `generated`, formatting-only) and `180`-day observation window (`observation_window_days=180`), marking recent or ambiguous commits `"unknown"` and excluding them from supervised training/evaluation.
4. **Leakage-Free 68-Feature Dataset (`ml/features/feature_builder.py`):**
   - Build the exact 68 base features matching `FEATURE_SCHEMA_DEFINITIONS` order (`commits` sorted ascending with monotonic timestamp batching `< t_c`).
   - Non-Python repositories (`hono`) leave Python AST features as `None` (`ast_py_files_analyzed=0`) without fabricating metrics.

---

## 3. Proposed Cross-Repository Validation Design

1. **Strategy A — Within-Repository Temporal Evaluation:**
   - For each eligible repository (`fastapi`, `httpx`, `click`, `hono`), split supervised commits chronologically (`70%` train / `15%` validation / `15%` untouched test), train LR/RF/XGBoost from scratch on that repository's train split, freeze thresholds on validation, and report held-out test metrics.
2. **Strategy B — Cross-Repository Transfer Evaluation (Zero Retraining):**
   - Evaluate the **frozen FastAPI production models** (LR, RF, XGBoost + FastAPI thresholds) directly on ALL eligible commits of `httpx`, `click`, and `hono` without retraining or tuning thresholds on external labels.
3. **Strategy C — Leave-One-Repository-Out (LORO) Evaluation:**
   - Across the 4-repository corpus (`fastapi`, `httpx`, `click`, `hono`), hold out 1 repository completely (`D_test = R_k`), take the remaining 3 repositories, split each chronologically or use chronological tail across the training repos (`85%` fit / `15%` validation strictly within training repos) to fit LR/RF/XGBoost and select decision thresholds, and evaluate on the untouched held-out repository `R_k`.
4. **Strategy D — Repository-Level Holdout & Statistical Reliability:**
   - Note positive counts, prevalence differences (crucial before comparing PR-AUC across repositories!), bootstrap 95% confidence intervals where $N_{pos} \ge 10$, calibration diagnostics (Platt/Sigmoid & Isotonic fit strictly on FastAPI validation / LORO validation folds without touching test sets), domain/feature/label/concept drift metrics (KS statistic, missing-rate deltas, PSI-style / mean Z-score shift), and SHAP rank stability (Spearman $\rho$ & Top-10 overlap across repositories).

---

## 4. Storage & Separation Architecture

- **Production Artifacts (Frozen & Untouched):** `backend/artifacts/models/`
- **Evaluation Datasets (Isolated):** `backend/data/evaluation/<repo_id>/` (`repo/`, `commits.jsonl`, `issues.jsonl`, `pull_requests.jsonl`, `commit_labels.jsonl`, `features/commit_features.jsonl`, provenance manifests)
- **Experimental Evaluation & Registry Outputs:** `backend/artifacts/experiments/`
  - `experimental_registry.json`
  - `cross_repo_evaluation_summary.json`
  - `calibration_analysis.json`
  - `domain_shift_analysis.json`
  - `shap_stability_analysis.json`
  - Separate experimental model `.joblib` files (never overwriting `selected_model_pipeline.joblib`).
