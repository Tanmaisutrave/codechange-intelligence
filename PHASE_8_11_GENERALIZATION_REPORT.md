# PHASE 8.11 — Cross-Repository Model Validation & Generalization Report

## 1. Executive Summary

We conducted an empirical cross-repository validation study of **CodeChange Intelligence** across four real open-source repositories spanning two ecosystems (**Python**: `fastapi/fastapi`, `encode/httpx`, `pallets/click`; **TypeScript**: `honojs/hono`) plus three documented inference-only controls (`pallets/itsdangerous`, `pallets/markupsafe`, `octocat/Hello-World`). All original `fastapi` production datasets (`backend/data/raw/fastapi/`, `backend/data/processed/fastapi/`) and trained production artifacts (`backend/artifacts/models/`) remain unmodified and bit-identical via SHA-256 verification.

**Bottom Line:** While the FastAPI-trained `Random Forest` achieves strong in-domain chronological test discrimination (`ROC-AUC = 0.9721`, `PR-AUC = 0.4219`, `Brier = 0.0245` on `1,020` held-out test commits with `27` positives), **generalization degrades substantially under zero-retrain cross-repository transfer and Leave-One-Repository-Out (LORO) evaluation**—moderately on same-language Python (`encode/httpx`: frozen Random Forest `ROC-AUC = 0.8165 [0.7796, 0.8506]`, `PR-AUC = 0.2511 [0.1764, 0.3461]`, Recall `0.1333` at threshold `0.70`), and sharply on cross-language TypeScript (`honojs/hono`: frozen Random Forest `ROC-AUC = 0.6681 [0.6230, 0.7078]`, `PR-AUC = 0.1724 [0.1437, 0.2192]`, Recall `0.0000` at threshold `0.70`, `FPR = 0.0000`). Across both external benchmarks, `>50%` of the 68 features exhibit KS drift `>= 0.30` and label prevalence jumps 5x–9x relative to FastAPI's training split (`0.82%` train -> `5.53%` in `httpx` and `9.37%` in `hono`). **Production deployment remains anchored strictly to the in-domain FastAPI `random_forest` baseline (`auto_promote_experimental = false`)**, while all LORO and post-hoc calibrated models are isolated under `backend/artifacts/experiments/`.

---

## 2. Evaluation Scope & Repository Selection

Candidate screening against GitHub REST metadata, license permissiveness, full Git history, closed `bug`-labeled issues, and Refined 180-day SZZ yield produced three cohort tiers (see [PHASE_8_11_GENERALIZATION_AUDIT.md](file:///d:/ML/ML%20Project-01/PHASE_8_11_GENERALIZATION_AUDIT.md)):

| Repository | Language | License | Total Commits | Issues / PRs (Fetched) | SZZ Pos (`1`) | SZZ Neg (`0`) | Unknown (`unknown`) | Eligible Count | Positive Prevalence | Evaluation Tier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `fastapi/fastapi` | Python | MIT | 8,192 | 3,565 / 6,708 | 70 | 6,732 | 1,390 | 6,802 | 1.03% (`0.010291`) | Baseline Corpus + LORO + Temporal |
| `encode/httpx` | Python | BSD-3-Clause | 1,529 | 928 / 1,865 | 75 | 1,282 | 172 | 1,357 | 5.53% (`0.055269`) | Eligible Python Supervised + LORO + Transfer |
| `honojs/hono` | TypeScript | MIT | 3,033 | 1,906 / 2,958 | 184 | 1,780 | 1,069 | 1,964 | 9.37% (`0.093686`) | Eligible TypeScript Cross-Language + LORO + Transfer |
| `pallets/click` | Python | BSD-3-Clause | 3,416 | 1,830 / 1,921 | 2 | 2,667 | 747 | 2,669 | 0.07% (`0.000749`) | Sparse-Positive Transfer & Drift Diagnostics Only |
| `pallets/itsdangerous` | Python | BSD-3-Clause | 440 | 0 closed bug issues | — | — | — | — | — | Inference-Only Control (Excluded from Supervised Eval) |
| `pallets/markupsafe` | Python | BSD-3-Clause | 665 | 0 closed bug issues | — | — | — | — | — | Inference-Only Control (Excluded from Supervised Eval) |
| `octocat/Hello-World` | N/A | N/A | 3 | Toy demo | — | — | — | — | — | Inference-Only Toy Control (Excluded from Supervised Eval) |

Why `pallets/click` yielded only 2 SZZ positives: `click` primarily tracks fixes on PRs without `bug` issue links passing our strict Refined SZZ provenance filter (`linked_issue_lacks_bug_label`), yielding only `3` verified fixing commits and `2` unique bug-inducing commits. Rather than weakening SZZ strictness, `click` is documented honestly as `insufficient_positive_labels` for within-repo temporal training & LORO, and evaluated in frozen transfer/domain-shift diagnostics with explicit small-sample warnings.

---

## 3. Dataset Acquisition, SZZ Labeling & Feature Pipeline Integrity

External evaluation pipelines reused the exact Phase 8.3–8.5 scripts via `backend/scripts/prepare_eval_datasets.py`:
- **Provenance & Validation (`backend/data/evaluation/datasets_manifest.json`):** `httpx`, `click`, and `hono` all completed GitHub acquisition (`github_complete: true`), passed Refined 180-day SZZ validation (`error_count: 0`, `warning_count: 0`), and passed 68-feature schema & future-leakage validation (`feature_validation_passed: true`, `leakage_checks_passed: true`).
- **Right-Censoring Protection:** Commits in the final 180 days prior to each repository snapshot were labeled `"unknown"` (`1,390` FastAPI, `172` httpx, `747` click, `1,069` hono) and excluded cleanly prior to supervised splitting or evaluation.
- **Schema & Leakage Fix Discovered:** During initial `httpx` feature validation, an early verified addition-only bug fix preceded `earliest_fix_confirm` (which previously considered only accepted SZZ traces), causing a false-positive `future_bug_confirmation_leak` warning on `file_prior_bug_fix_sum`. Updated `feature_validator.py` and `build_features.py` to track `earliest_verified_fix_epoch` separately from `earliest_szz_trace_epoch`, then regenerated `httpx` features cleanly (`validation_passed: true`, `leakage_checks_passed: true`).
- **Cross-Language AST Honesty:** For TypeScript repository `honojs/hono`, Python AST parser counts stayed `ast_py_files_analyzed = 0` with `ast_*` metrics emitted cleanly as `null` (`NaN` before model pipeline imputation) rather than zero-padded or fabricated.

---

## 4. Experimental Design & Split Strategy Overview

Implemented in [backend/ml/evaluation/cross_repo.py](file:///d:/ML/ML%20Project-01/backend/ml/evaluation/cross_repo.py) and executed by [backend/scripts/run_cross_repo_evaluation.py](file:///d:/ML/ML%20Project-01/backend/scripts/run_cross_repo_evaluation.py):
- **Strategy A — Within-Repository Chronological Split (70% / 15% / 15%):** Each eligible repository is trained, threshold-tuned (validation `max_fpr = 0.30`), and tested strictly on its own timeline.
- **Strategy B — Leave-One-Repository-Out (LORO):** Across `{fastapi, httpx, hono}`, each repository is held out completely while the remaining two repositories are chronologically split 85%/15% into `train` and `validation`. Zero held-out commits enter feature imputation/scaling, class weighting, model fitting, or threshold selection.
- **Strategy C — Zero-Retrain Frozen Cross-Repository Transfer:** Frozen Phase 8.6 FastAPI `LogisticRegression`, `RandomForest`, and `XGBoost` pipelines and their frozen validation thresholds (`LR=0.65`, `RF=0.70`, `XGB=0.90`) are evaluated directly on full `httpx`, `hono`, and `click` supervised sets without adaptation, with 300-iteration stratified bootstrap 95% CIs where `N_pos >= 10`.

---

## 5. Within-Repository Temporal Validation Results

Held-out test metrics from chronological 70/15/15 splits (`cross_repo_evaluation_summary.json`):

| Repository | Pos / Val Pos / Test Pos | Model | Frozen Thr | Test PR-AUC | Test ROC-AUC | Test Precision | Test Recall | Test F1 | Test FPR | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `fastapi` | 39 / 4 / 27 | Logistic Regression | 0.65 | 0.2939 | 0.7974 | 0.3600 | 0.3333 | 0.3462 | 0.0161 | 0.0310 |
| `fastapi` | 39 / 4 / 27 | **Random Forest (Val Winner)** | 0.70 | 0.4219 | 0.9721 | 0.6667 | 0.0741 | 0.1333 | 0.0010 | 0.0245 |
| `fastapi` | 39 / 4 / 27 | XGBoost | 0.90 | 0.4766 | 0.9670 | 0.7000 | 0.2593 | 0.3784 | 0.0030 | 0.0275 |
| `httpx` | 70 / 4 / 1 | Logistic Regression | 0.6786 | 0.0435 | 0.8916 | 0.0000 | 0.0000 | 0.0000 | 0.0493 | 0.0674 |
| `httpx` | 70 / 4 / 1 | **Random Forest (Val Winner)** | 0.35 | 0.2500 | 0.9852 | 0.2500 | 1.0000 | 0.4000 | 0.0148 | 0.0203 |
| `httpx` | 70 / 4 / 1 | XGBoost | 0.15 | 0.0556 | 0.9163 | 0.0000 | 0.0000 | 0.0000 | 0.0690 | 0.0126 |
| `hono` | 162 / 16 / 6 | Logistic Regression | 0.80 | 0.1672 | 0.7670 | 0.1000 | 0.5000 | 0.1667 | 0.0934 | 0.1420 |
| `hono` | 162 / 16 / 6 | **Random Forest (Val Winner)** | 0.6646 | 0.1510 | 0.6949 | 0.1250 | 0.1667 | 0.1429 | 0.0242 | 0.0965 |
| `hono` | 162 / 16 / 6 | XGBoost | 0.7726 | 0.1413 | 0.7122 | 0.0625 | 0.1667 | 0.0909 | 0.0519 | 0.0947 |
| `click` | `positive_count = 2` | *Not Run (`insufficient_positive_labels`)* | — | — | — | — | — | — | — | — |

**Small-Sample Split Warning:** Most SZZ bug-inducing commits occur early in a repository's history while later commits remain under shorter observation tails. Consequently, `httpx` test contains only **1 positive** commit out of 204 (`0.49%`) and `hono` test contains only **6 positives** out of 295 (`2.03%`). Within-repo test metrics on `httpx` and `hono` carry high variance; cross-repo transfer and LORO provide much larger held-out positive counts (`70`, `75`, `184`). Notably, even when trained specifically on `hono` (where `ast_*` columns are completely missing so sklearn `SimpleImputer` skips them), TypeScript discrimination (`ROC-AUC ~0.69–0.77`, `PR-AUC ~0.14–0.17`) lags Python within-repo performance because structural AST complexity signals are absent.

---

## 6. Cross-Repository Zero-Retrain Transfer Results (Frozen FastAPI Models)

Evaluating frozen FastAPI models directly on target repositories (zero target retraining or threshold retuning):

| Target Repo | Pos / Total (Prev) | Model (FastAPI Thr) | PR-AUC [95% CI] | ROC-AUC [95% CI] | Precision | Recall | F1 | F0.5 | FPR | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `httpx` | 75 / 1,357 (5.53%) | Logistic Regression (0.65) | 0.1688 [0.1291, 0.2325] | 0.8042 [0.7574, 0.8404] | 0.1207 | 0.7867 | 0.2092 | 0.1452 | 0.3354 | 0.3066 |
| `httpx` | 75 / 1,357 (5.53%) | **Random Forest* (0.70)** | **0.2511** [0.1764, 0.3461] | 0.8165 [0.7796, 0.8506] | 0.2778 | 0.1333 | 0.1802 | 0.2283 | 0.0203 | 0.0922 |
| `httpx` | 75 / 1,357 (5.53%) | XGBoost (0.90) | 0.1754 [0.1393, 0.2484] | **0.8276** [0.7952, 0.8575] | 0.2174 | 0.0667 | 0.1020 | 0.1497 | 0.0140 | 0.0822 |
| `hono` | 184 / 1,964 (9.37%) | Logistic Regression (0.65) | **0.2265** [0.1807, 0.2866] | 0.6493 [0.6092, 0.6870] | 0.6667 | 0.0109 | 0.0214 | 0.0510 | 0.0006 | 0.0905 |
| `hono` | 184 / 1,964 (9.37%) | **Random Forest* (0.70)** | 0.1724 [0.1437, 0.2192] | **0.6681** [0.6230, 0.7078] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0917 |
| `hono` | 184 / 1,964 (9.37%) | XGBoost (0.90) | 0.1653 [0.1398, 0.2046] | 0.6653 [0.6215, 0.7022] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0939 |
| `click`† | 2 / 2,669 (0.07%) | Random Forest* (0.70) | 0.0309 [CI N/A] | 0.8691 [CI N/A] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0011 | 0.0310 |
| `click`† | 2 / 2,669 (0.07%) | Logistic Regression (0.65) | 0.1688 [CI N/A] | 0.9121 [CI N/A] | 0.0029 | 1.0000 | 0.0058 | 0.0036 | 0.2568 | 0.2500 |

*\*Production default model. †`click` has `n_pos = 2 < 10`; bootstrap CI omitted and binary threshold metrics are unstable.*

**Key Takeaways:**
1. **Ranking Partially Transfers Within Python (`httpx`):** Frozen FastAPI models retain `0.80–0.83` ROC-AUC and `0.17–0.25` PR-AUC (3.0x–4.5x over the `0.055` baseline prevalence) on `httpx`.
2. **Frozen Threshold Failure on Cross-Language (`hono`):** At FastAPI's conservative threshold `0.70` (`0.90` for XGBoost), RF and XGBoost flag **zero commits (`Recall = 0.00`)** on `hono` because missing Python AST features force mean RF score down to `0.0054` (`obs = 0.0937`).

---

## 7. Leave-One-Repository-Out (LORO) Results

Multi-repository LORO generalization on `{fastapi, httpx, hono}` (threshold selected strictly on non-held-out validation union):

| Held-Out Repo | Training Repos | Train / Val / Held (Pos) | Val Winner (Thr) | Random Forest Held-Out (PR-AUC / ROC-AUC / R / P) | XGBoost Held-Out (PR-AUC / ROC-AUC / R / P) | Logistic Reg Held-Out (PR-AUC / ROC-AUC / R / P) |
|---|---|---|---|---|---|---|
| `fastapi` | `httpx + hono` | 2,822 (252) / 499 (7) / 6,802 (70) | LR (0.75) | 0.1307 / 0.9294 / 0.3000 / 0.2211 | 0.1286 / 0.9283 / 0.4429 / 0.1574 | 0.1068 / 0.8747 / 0.5429 / 0.0898 |
| `httpx` | `fastapi + hono` | 7,451 (221) / 1,315 (33) / 1,357 (75) | XGBoost (0.75) | 0.1599 / 0.7883 / 0.2667 / 0.1754 | 0.1893 / 0.7713 / 0.2933 / 0.2716 | 0.2005 / 0.8085 / 0.8533 / 0.1074 |
| `hono` | `fastapi + httpx` | 6,935 (117) / 1,224 (28) / 1,964 (184) | XGBoost (0.60) | 0.1073 / 0.5432 / 0.0000 / 0.0000 | 0.1142 / 0.5405 / 0.0000 / 0.0000 | 0.1383 / 0.6008 / 0.0000 / 0.0000 |

Combining `httpx + hono` (`252` positives) produces strong held-out `fastapi` ranking (`RF ROC-AUC = 0.9294`, `Recall = 0.30`, `PR-AUC = 0.1307`), demonstrating partial cross-project risk signal transfer when Python AST is available on the target. Conversely, training purely on Python repositories (`fastapi + httpx`) fails on TypeScript (`hono ROC-AUC = 0.54–0.60`, `Recall = 0.00` across all three model families), worse than even raw FastAPI transfer (`0.67`).

---

## 8. Feature-Importance Stability & Cross-Repo Transfer Findings

1. **Random Forest** achieves the highest zero-retrain transfer `PR-AUC` (`0.2511`) on same-language Python (`httpx`), preserving a low false-positive rate (`2.03%`).
2. **Logistic Regression** exhibits extreme threshold sensitivity / over-prediction on `httpx` (`FPR = 33.5%`, `Brier = 0.3066`) yet yields higher PR-AUC ranking than tree models when `ast_*` features vanish on `hono` (`0.2265` vs `0.1724` RF).
3. **Tree models rely heavily on Python AST structure (`ast_max_nesting_depth_max`, `ast_max_function_length_max`, `ast_exception_handling_count_sum`)**—helpful when Python AST is populated, detrimental when applied blindly to TypeScript without target-language structural features.

---

## 9. Probability Calibration & Threshold Sensitivity

Post-hoc **Platt Sigmoid** and **Isotonic** calibrators were fit strictly on FastAPI validation (`1,021` commits, **`4` positives**) and stored as experimental artifacts only:

| Evaluation Set (`n`, Pos) | Uncalibrated Brier / ECE (Mean P vs Obs Rate) | Platt Sigmoid Brier / ECE | Isotonic Brier / ECE |
|---|---|---|---|
| `fastapi_test` (1,020, 27 pos) | `0.0245` / `0.0736` (`5.59%` vs `2.65%`) | **`0.0207` / `0.0374`** (`1.15%` vs `2.65%`) | `0.0215` / `0.0835` (`1.03%` vs `2.65%`) |
| `httpx` (1,357, 75 pos) | `0.0922` / `0.1460` (`18.66%` vs `5.53%`) | **`0.0490` / `0.0316`** (`4.10%` vs `5.53%`) | `0.0565` / `0.0575` (`4.23%` vs `5.53%`) |
| `hono` (1,964, 184 pos) | `0.0917` / `0.1159` (`0.54%` vs `9.37%`) | `0.0936` / `0.1248` (`0.01%` vs `9.37%`) | `0.0937` / `0.0937` (`0.00%` vs `9.37%`) |

**Threshold Sensitivity (`fastapi_test` vs `httpx` vs `hono`, uncalibrated RF):**
- On `fastapi_test`, `thr = 0.50` maximizes F1 (`0.5070`, `Precision = 0.4091`, `Recall = 0.6667`, `FPR = 0.0262`) whereas the validation-selected `0.70` operates at high precision (`0.6667`) / low recall (`0.0741`).
- On `httpx`, `thr = 0.50` raises recall to `0.3867` (`Precision = 0.1602`, `FPR = 0.1186`) vs `0.70` (`Recall = 0.1333`, `Precision = 0.2778`).
- On `hono`, scores collapse below `0.20` (`Recall = 0.0489` even at `thr = 0.05`) due to systematically unpopulated AST branches.

Because FastAPI validation contains only 4 positives, calibrator fit variance is high and fails to rescue prevalence shift on `hono`; raw uncalibrated probabilities remain safer to present transparently in production.

---

## 10. Domain Shift, Label Shift & Concept Drift Analysis

Compared against FastAPI's chronological training split (`4,761` commits, median churn `2.0`, median files `1.0`, `13.0%` Python-AST coverage, `0.82%` positive prevalence):

| Target Repo | Shifted Features (`KS >= 0.30`) | Mean Missing Delta | Py-AST Coverage (Base -> Ext) | Median Churn (Base -> Ext) | Median Author Commits (Base -> Ext) | Label Prevalence (Base -> Ext) | Top Drifted Features (`KS`) |
|---|---|---:|---:|---:|---:|---:|---|
| `httpx` | **57.35%** | 0.071 | `13.0%` -> `63.82%` | `2.0` -> `15.0` | `520.0` -> `89.0` | `0.82%` -> `5.53%` | `repo_hist_commit_count` (0.73), `lines_deleted` (0.53), `days_since_prev_repo_commit` (0.53) |
| `hono` | **57.35%** | **0.0192** | `13.0%` -> **`0.00%`** | `2.0` -> `17.0` | `520.0` -> `385.5` | `0.82%` -> **`9.37%`** | `ast_function_count_sum` (1.00), `ast_class_count_sum` (1.00), `ast_max_nesting_depth_max` (1.00) |
| `click` | **50.00%** | 0.0491 | `13.0%` -> `37.77%` | `2.0` -> `3.0` | `520.0` -> `87.0` | `0.82%` -> `0.07%` | `file_hist_avg_churn_max` (0.59), `ast_exception_handling_count_sum` (0.56), `ast_unsupported_or_new_files` (0.51) |

- **Feature Distribution Shift ($P(X)$):** FastAPI commits include vast documentation/translation Markdown PRs (`median churn = 2.0`, `13%` touching `.py`), whereas `httpx` (`63.8%` `.py`) and `hono` (`0%` `.py`, `median churn = 17.0`) differ structurally.
- **Label Distribution Shift ($P(Y)$):** Issue-tagging practices and SZZ traceability vary by over 100x across projects (`0.07%` click -> `0.82%` FastAPI train -> `5.53%` httpx -> `9.37%` hono).
- **Concept Drift ($P(Y|X)$):** Identical static thresholds (`0.70`) map to completely different posterior probabilities and false-positive tradeoffs across codebases.

---

## 11. SHAP Attribution Stability Across Repositories

Comparing global `TreeExplainer(tree_path_dependent, probability)` feature rankings (`250` sampled commits per repository) against `fastapi`:

| Comparison Repo | Spearman $\rho$ | Top-10 Overlap | Top-10 Jaccard | Top-5 Features in Target |
|---|---:|---:|---:|---|
| `httpx` | **0.9535** | 9 / 10 | 0.8182 | `ast_max_nesting_depth_max`, `ast_max_function_length_max`, `ast_exception_handling_count_sum`, `msg_length`, `avg_churn_per_file` |
| `hono` | **0.9689** | 9 / 10 | 0.8182 | `ast_max_nesting_depth_max`, `ast_max_function_length_max`, `ast_avg_function_length_mean`, `ast_exception_handling_count_sum`, `ast_conditional_count_sum` |
| `click` | **0.9786** | 8 / 10 | 0.6667 | `ast_max_nesting_depth_max`, `avg_churn_per_file`, `msg_length`, `ast_max_function_length_max`, `ast_exception_handling_count_sum` |

**Crucial Methodological Observation:** Why is `hono` Spearman rank correlation `0.9689` despite failing out-of-distribution (`ROC-AUC = 0.668`)? Because `TreeSHAP` measures sensitivity of the **fixed FastAPI Random Forest splits**! On `hono`, missingness-indicator & median-imputed branches for `ast_*` consistently route every TypeScript commit onto negative-direction leaf paths (`mean_p = 0.0054`), producing large, stable negative SHAP attributions—not causal proof of TypeScript defect drivers.

---

## 12. Production Model Protection & Experimental Model Registry

- **Production Artifacts Protected:** All 5 baseline checkpoints (`commits.jsonl`, `commit_labels.jsonl`, `commit_features.jsonl`, `selected_model_pipeline.joblib`, `global_feature_importance.json`) match their pre-Phase 8.11 SHA-256 digests identically, verified in `tests/test_cross_repo_evaluation.py`.
- **Isolated Registry (`backend/storage/experimental_registry.py` -> `backend/artifacts/experiments/experimental_registry.json`):** Stores 5 experimental models (`exp-loro-excl-fastapi-logistic_regression`, `exp-loro-excl-httpx-xgboost`, `exp-loro-excl-hono-xgboost`, `exp-cal-random_forest-platt_sigmoid`, `exp-cal-random_forest-isotonic`) with `auto_promote_experimental: false`, `is_production_default: false`, `production_default_model: "random_forest"`, and API path sanitization stripping local directories.

---

## 13. Backend & Frontend Integration Summary

- **Backend Schema, Service & Route:** Added `CrossRepoEvaluationResponse` in [backend/app/schemas/prediction.py](file:///d:/ML/ML%20Project-01/backend/app/schemas/prediction.py), `get_cross_repo_evaluation_overview()` in [backend/app/services/metrics_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/metrics_service.py), and `GET /api/v1/metrics/cross-repository` in [backend/app/api/prediction.py](file:///d:/ML/ML%20Project-01/backend/app/api/prediction.py). Missing experiment directories gracefully return `available: false` without breaking existing `/api/v1/metrics` behavior.
- **Frontend Model Insights Extension:** Added API types in [frontend/src/types/api.ts](file:///d:/ML/ML%20Project-01/frontend/src/types/api.ts), `fetchCrossRepoEvaluation()` in [frontend/src/services/metricsService.ts](file:///d:/ML/ML%20Project-01/frontend/src/services/metricsService.ts), and modular `<CrossRepoGeneralizationSection />` ([CrossRepoGeneralizationSection.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/CrossRepoGeneralizationSection.tsx)) wired into [ModelInsightsPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/ModelInsightsPage.tsx) with explicit empty-state handling when unavailable.

---

## 14. Verification & Test Suite Evidence

- **Backend Test Suite:** Verified with `.\.venv\Scripts\python.exe -m pytest -v` (`53 passed, 5 warnings in 69.59s` across Phases 8.2–8.11 including 7 tests in [test_cross_repo_evaluation.py](file:///d:/ML/ML%20Project-01/backend/tests/test_cross_repo_evaluation.py)).
- **Frontend Verification:** Verified inside `frontend/` with `pnpm test --run` (`5 passed across 2 test files` including [crossRepoInsights.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/__tests__/crossRepoInsights.test.tsx)), `pnpm run lint` (`0 errors`, 9 pre-existing React effect warnings), and `pnpm run build` (`tsc -b && vite build` succeeded in `1.69s`).
- **Workspace Cleanliness:** `git status --untracked-files=all --short` confirms `backend/data/evaluation/` is ignored cleanly and zero tokens/secrets/`.venv` artifacts are exposed.

---

## 15. Known Limitations & Honest Negative Results

1. **Cross-Language Failure Without Native AST:** Models trained strictly on Python + Python-AST repositories fail when transferred zero-shot to TypeScript (`hono` ROC-AUC `0.668` frozen / `0.54` LORO, Recall `0.00`).
2. **SZZ Yield Sensitivity to Issue Hygiene:** Well-maintained Python projects like `pallets/click` (`3,416` commits) can still produce `<5` verified SZZ positives when `bug` labels are not consistently cross-linked to fix commits.
3. **Late-History Right-Censoring:** Within-repo chronological splits leave very few positive labels in late test slices (`httpx` test `1` positive, `hono` test `6` positives), inflating variance.
4. **Uncalibrated Default Scores:** FastAPI validation (`4` positives) is too small to reliably calibrate out-of-distribution probabilities via Platt or Isotonic regression.

---

## 16. Recommendations for Next Phase

1. Add **tree-sitter multi-language structural AST extraction** (JavaScript/TypeScript, Go, Java, Rust) behind identical language-agnostic complexity columns before claiming cross-language support.
2. Require **multi-repository training (`N >= 10` repositories)** stratified by ecosystem with **prevalence-aware target threshold recalibration** when enough labeled target samples exist.
3. Surface per-prediction **KS domain-shift warnings** on the Commit Intelligence UI whenever an onboarded repository lacks target AST coverage or exhibits `>= 50%` shifted features.

---

## 17. Reproducibility Instructions

```powershell
# 1. Prepare evaluation datasets (requires backend/.env GITHUB_TOKEN for API fetch if not cached)
cd backend
.\.venv\Scripts\python.exe scripts/prepare_eval_datasets.py --repos httpx click hono

# 2. Execute cross-repository evaluation, LORO, calibration, domain shift, and SHAP stability
.\.venv\Scripts\python.exe scripts/run_cross_repo_evaluation.py

# 3. Verify backend and frontend test suites + production build
.\.venv\Scripts\python.exe -m pytest -v
cd ..\frontend
pnpm test --run
pnpm run lint
pnpm run build
```
