# Phase 8.7 — SHAP-Based Model Explainability Report

## 1. Executive Summary

Phase 8.7 implemented a complete, additive, model-specific SHAP explainability system (`shap 0.54.1`) across the trained `fastapi/fastapi` defect-prediction pipelines (`Random Forest`, `XGBoost 3.4.1`, and `Logistic Regression`), generated global and local visualizations, added a cached FastAPI explanation endpoint, and verified zero-error mathematical additivity and full backend test passage.

- **Primary selected model explained:** `random_forest` (`selected_model_pipeline.joblib`, frozen threshold `0.70`, SHA-256 `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`).
- **Commits explained in batch run:** `250` representative commits (prioritizing all `70` SZZ positives plus deterministically sampled chronological records with `random_state=42`).
- **Training-only background sample:** `100` commits (`25` positive, `75` negative) sampled strictly from the chronological `train` split (`test` never used as SHAP background).
- **Additivity verification:** Passed across all 3 models (`max_abs_error = 0.0` for `random_forest` and `logistic_regression`, `1.395e-07` for `xgboost`).
- **Full Backend Test Suite:** `36 passed, 7 warnings in 45.11s` (`0` failures, `0` skipped).
- **Upstream datasets, trained models, and frontend untouched:** SHA-256 checksums verified unchanged.

---

## 2. SHAP Architecture & Modules

| Module | Path | Responsibility |
| --- | --- | --- |
| Feature Mapping | `backend/ml/explainability/feature_mapping.py` | Recovers exact `83` transformed feature names (`68` base features + `15` `SimpleImputer(add_indicator=True)` `__is_missing` indicators), validates 1:1 against `classifier.n_features_in_`, and aggregates missingness-indicator SHAP contributions cleanly back onto base feature names while preserving exact sum identity. |
| SHAP Explainers | `backend/ml/explainability/shap_explainer.py` | Samples training-only background (`extract_training_background`), instantiates model-specific SHAP explainers (`ModelShapExplainer`), extracts positive class index (`1`), and audits additivity against `predict_proba[:, 1]`. |
| Explanation Text | `backend/ml/explainability/explanation_text.py` | Translates raw feature values (including explicit `null`/missing indicators) and SHAP contributions into factual, non-causal risk statements and structured summaries. |
| Plots | `backend/ml/explainability/plots.py` | Generates headless `matplotlib` (`Agg`, `160` DPI) global bar, summary beeswarm, local waterfall, and local force PNG plots under `backend/artifacts/explainability/plots/`. |
| Orchestrator & CLI | `backend/ml/explainability/pipeline.py`, `backend/scripts/run_shap_explainability.py` | Executes global cross-model and local commit explainability workflows, persists JSON/JSONL artifacts, and writes SHA-256 provenance manifests. |
| FastAPI Endpoint | `backend/app/api/explanations.py`, `backend/app/services/explanation_service.py`, `backend/app/schemas/explanations.py` | Serves `GET /api/v1/explanations/{commit_sha}` with SHA validation (`400`), missing commit (`404`), unavailable artifact (`503`), zero path leakage, and cached single-load explainer state. |

---

## 3. Model-Specific Explanation Methods & Preprocessing Mapping

Inspecting `selected_model_pipeline.joblib` confirmed that `SimpleImputer(strategy="median", add_indicator=True)` expands the `68` base features into **`83` transformed inputs** (`68` imputed numerics + `15` missingness indicators derived from `imputer.indicator_.features_`). SHAP values are always computed in the exact `83`-dimensional classifier space before rolling `col__is_missing` into `col` for human interpretation:

| Model | SHAP Explainer | Output Space | Base Value | Additivity Check (`250` Commits) |
| --- | --- | --- | ---: | --- |
| **Random Forest (Selected)** | `TreeExplainer(tree_path_dependent, probability)` (`pos_class_idx=1`) | `probability` | `0.500000` | `max_abs_error = 0.0` (Passed) |
| **XGBoost (`3.4.1`)** | `TreeExplainer(interventional, model_output='probability')` | `probability` | `0.249132` | `max_abs_error = 1.395e-07` (Passed) |
| **Logistic Regression** | `LinearExplainer(independent, log_odds)` (`sigmoid(base + sum(sv))`) | `log_odds` | `-7.872998` | `max_abs_error = 0.0` (Passed) |

---

## 4. Global Feature Importance (Top Features across `250` Commits)

### Random Forest (Primary Selected Model — Probability Space `mean |SHAP|`)
1. `ast_max_nesting_depth_max` (`0.05482`)
2. `ast_max_function_length_max` (`0.03721`)
3. `ast_exception_handling_count_sum` (`0.03278`)
4. `ast_avg_function_length_mean` (`0.03142`)
5. `ast_conditional_count_sum` (`0.02696`)
6. `avg_churn_per_file` (`0.02288`)
7. `ast_loop_count_sum` (`0.02161`)
8. `lines_added` (`0.01709`)
9. `msg_length` (`0.01684`)
10. `ast_function_count_sum` (`0.01636`)

### Secondary Model Comparison (Top-5 `mean |SHAP|`)
- **XGBoost (`probability` space):** `ast_avg_function_length_mean` (`0.05449`), `ast_max_nesting_depth_max` (`0.05038`), `avg_churn_per_file` (`0.02709`), `ast_max_function_length_max` (`0.02104`), `msg_length` (`0.02006`).
- **Logistic Regression (`log_odds` space):** `file_prev_bug_inducing_max` (`3.6047`), `ast_max_nesting_depth_max` (`2.7843`), `developer_change_entropy` (`1.8533`), `file_prev_bug_inducing_sum` (`1.6546`), `ast_conditional_count_sum` (`1.5930`).

---

## 5. Local Commit Explanation Example (`410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327`)

- **Predicted probability:** `0.48994474` (`selected_threshold = 0.70`, `predicted_class = 0`, `base_value = 0.500000`)
- **Reconstructed probability:** `0.48994474` (`additivity_abs_error = 0.0`)
- **Strongest risk-increasing rolled-up contributors:** `ast_max_nesting_depth_max` (`+0.04595`), `ast_max_function_length_max` (`+0.04232`), `ast_avg_function_length_mean` (`+0.03732`), `ast_exception_handling_count_sum` (`+0.03477`), `ast_conditional_count_sum` (`+0.03467`).
- **Strongest risk-reducing contributors:** `repo_hist_commits_7d=126` (`-0.10324`), `msg_length=47` (`-0.07945`), `repo_hist_commits_30d=209` (`-0.01729`), `file_hist_churn_mean=1016.7` (`-0.01551`), `avg_churn_per_file=146.8` (`-0.01522`).

---

## 6. Generated Artifacts & Visualizations (`backend/artifacts/explainability/`)

- **Structured outputs:** `global_feature_importance.json`, `global_shap_summary.json`, `local_commit_explanations.jsonl` (`250` records), `explainability_metadata.json`, `explainability_manifest.json` (mirrored to `backend/data/manifests/fastapi_shap_explainability_manifest.json`).
- **Plots generated (`plots/`, `8` PNG files):**
  - Global bar plots: `shap_global_bar_random_forest.png`, `shap_global_bar_xgboost.png`, `shap_global_bar_logistic_regression.png`
  - Summary beeswarm: `shap_summary_beeswarm_random_forest.png`
  - Local waterfalls: `local_waterfall_410270fa3b.png`, `local_waterfall_ea43f227e5.png`, `local_waterfall_678bed2fc9.png`
  - Local force plot: `local_force_410270fa3b.png`

---

## 7. API Integration & Test Verification

- **Endpoint:** `GET /api/v1/explanations/{commit_sha}?repo_id=fastapi`
  - Returns HTTP `200` with `CommitExplanationResponse` (`additivity_check.passed == true`). Verified live against commit `410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327` (`predicted_risk_probability = 0.48994474`).
  - Returns HTTP `400` (`invalid_commit_sha`), HTTP `404` (`commit_not_found`), and HTTP `503` (`explainability_artifacts_unavailable`) without leaking filesystem paths.
- **CLI example commands (from `backend/`):**
  ```powershell
  # Global & local batch explainability for selected model + comparison
  .\.venv\Scripts\python.exe scripts/run_shap_explainability.py --repo-id fastapi --background-size 100 --explain-count 250

  # Explain a specific commit SHA alongside global plots
  .\.venv\Scripts\python.exe scripts/run_shap_explainability.py --repo-id fastapi --commit-sha 410270fa3bac8b9f8b46bf1f5a1a3f06f3ede327
  ```
- **Complete backend test suite (`pytest -v` in `backend/`):** `36 passed, 7 warnings in 45.11s` (`0` failures, `0` skipped; includes `3` comprehensive test suites in `tests/test_shap_explainability.py`).

---

## 8. Limitations & Computational Considerations

1. **Correlational Attribution Only:** High SHAP importance of pre-commit Python AST complexity (`ast_max_nesting_depth_max`, etc.) reflects learned associations differentiating Python code commits from docs/Markdown commits in `fastapi/fastapi`, not defect causality.
2. **Missingness Indicators Split:** Because `SimpleImputer(add_indicator=True)` supplies missingness flags alongside imputed medians, rolling `col__is_missing` back into `col` makes human summaries concise while preserving exact probability additivity; `shap_values_transformed` preserves the raw `83`-feature breakdown for full transparency.
3. **Runtime Profile:** Random Forest path-dependent `TreeExplainer` explained `250` commits plus `XGBoost` interventional (`bg=100`), `LogisticRegression` `LinearExplainer`, and `8` PNG plots in `~14` seconds total. FastAPI request-time latency uses cached state (`@lru_cache`) so global explanations are never recomputed per request.
