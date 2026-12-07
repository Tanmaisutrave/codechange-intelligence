# Phase 8.5 — Feature Engineering Report

## 1. Executive Summary

Phase 8.5 implemented a deterministic, leakage-free point-in-time feature engineering pipeline under `backend/ml/features/` and executed it across the full real `fastapi/fastapi` dataset (`8,192` commits, joined to `commit_labels.jsonl` from Phase 8.4).

- **Total commits processed:** `8,192` (`8,192` unique `commit_sha` feature records emitted).
- **Actual feature count:** `68` features across `6` groups (`commit`, `developer`, `file_history`, `entropy`, `ast`, `temporal`), all schema-documented in `backend/data/processed/fastapi/features/feature_schema.json`.
- **Label integration:** All three states preserved verbatim — `70` Positive (`1`), `6,732` Proxy Negative (`0`), `1,390` `unknown` (`6,802` supervised training-eligible commits).
- **Validation & Leakage Audit:** `passed: true`, `leakage_checks_passed: true`, `invalid_value_count: 0`, `error_count: 0`, `warning_count: 0`.
- **Full Backend Test Suite:** `29 passed, 3 warnings in 20.61s` (`0` failures, `0` skipped).
- **Raw & SZZ datasets untouched:** SHA-256 checksums of `commits.jsonl`, `commit_labels.jsonl`, `szz_traces.jsonl`, and `verified_bug_fixes.jsonl` verified unchanged. No ML models or SHAP explainers were trained in this phase.

---

## 2. Feature Architecture

| Module | Path | Responsibility |
| --- | --- | --- |
| Commit Features | `backend/ml/features/commit_features.py` | Extracts commit size, status counts, affected directories/extensions, message lengths/token indicators, and Git DAG parent counts (`21` features). |
| Developer History | `backend/ml/features/developer_features.py` | Resolves stable author identity via `author_email` (falling back to `author_name` only if empty) and computes strictly `< t_c` author counts, 30d activity, tenure rate, recency, distinct touched files, and confirmed bug-inducing history (`7` features). |
| File History | `backend/ml/features/file_history_features.py` | Tracks per-file history with rename continuity (`previous_path`) strictly `< t_c`, aggregating sum/mean/max/min across touched files (`18` features). |
| Change Entropy | `backend/ml/features/entropy_features.py` | Computes normalized Shannon entropy $[0, 1]$ across file churn, directory churn, and prior developer file history (`3` features). |
| Pre-Commit Python AST | `backend/ml/features/ast_features.py` | Uses persistent `git cat-file --batch` (`GitBlobReader`) + `ast.parse` on `parent_shas[0]` blobs of pre-existing `.py`/`.pyi` files (`12` features). |
| Temporal Features | `backend/ml/features/temporal_features.py` | Derives UTC hour, weekday, weekend indicator, time since preceding repo commit, and historical repo commit counts `< t_c` (`7` features). |
| Feature Builder | `backend/ml/features/feature_builder.py` | Orchestrates chronological ascending batch execution by `author_timestamp_epoch`, integrates Phase 8.4 labels/provenance, and defines `FEATURE_SCHEMA_DEFINITIONS`. |
| Feature Validator | `backend/ml/features/feature_validator.py` | Validates schema consistency, duplicates, missing labels, NaN/inf, negative counts, AST null guards, and strict temporal/leakage invariants. |
| CLI Script | `backend/scripts/build_features.py` | CLI entrypoint writing `commit_features.jsonl`, `feature_schema.json`, `feature_quality_summary.json`, and `feature_build_manifest.json`. |

---

## 3. Feature Definitions & Mathematical Formulas

### Timestamp Selection
All point-in-time ordering uses `author_timestamp_epoch` in UTC (`author_timestamp_epoch_utc`), matching `commit_timestamp_epoch` in `commit_labels.jsonl`.

### Implemented Feature Groups (`68` Features Total)
- **A. Commit-Level (`21` features):** `files_changed`, `lines_added`, `lines_deleted`, `total_churn` (`lines_added + lines_deleted`), `avg_churn_per_file` (`total_churn / files_changed` or `0.0`), `max_file_churn`, `files_added`, `files_modified`, `files_deleted`, `files_renamed`, `directories_affected`, `extensions_affected`, `msg_length`, `msg_word_count`, `msg_has_fix_token`, `msg_has_feat_token`, `msg_has_refactor_token`, `msg_has_docs_token`, `msg_has_test_token`, `is_merge_commit`, `num_parents`.
- **B. Developer History (`7` features, `< t_c`):** `author_prev_commit_count`, `author_prev_bug_inducing_count`, `author_prev_commits_30d`, `author_prev_commit_freq_per_day` ($\text{total\_commits} / \max((t_c - t_{\text{first}}) / 86400, 1.0)$), `author_days_since_prev_commit` (`None` on first commit), `author_prev_modified_files_count`, `changed_files_distinct_prev_contributors`.
- **C. File History (`18` features, `< t_c`):** `file_prev_changes_{sum,mean,max}`, `file_prev_bug_inducing_{sum,max}`, `file_days_since_last_mod_{min,mean}`, `file_prev_authors_{mean,max}`, `file_hist_churn_{sum,mean,max}`, `file_hist_avg_churn_{mean,max}`, `file_hist_change_freq_30d_{sum,max}`, `file_prior_bug_fix_{sum,max}`.
- **D. Change Entropy (`3` features):** Normalized Shannon entropy for weight vector $(c_1, \dots, c_k)$ with $N = \sum_i c_i$:
  $$H_{\text{norm}} = \begin{cases} 0.0 & \text{if } k \le 1 \text{ or } N \le 0 \\ -\dfrac{\sum_{i: c_i > 0} (c_i / N)\log_2(c_i / N)}{\log_2(k)} & \text{if } k \ge 2 \end{cases}$$
  Applied to `file_change_entropy`, `directory_change_entropy`, and strictly `< t_c` `developer_change_entropy`.
- **E. Pre-Commit Python AST Complexity (`12` features, `parent_shas[0]`):** `ast_py_files_analyzed`, `ast_unsupported_or_new_files`, `ast_parse_errors`, `ast_function_count_sum`, `ast_class_count_sum`, `ast_max_nesting_depth_max`, `ast_avg_function_length_mean`, `ast_max_function_length_max`, `ast_conditional_count_sum`, `ast_loop_count_sum`, `ast_exception_handling_count_sum`, `ast_import_count_sum`.
- **F. Temporal (`7` features, UTC):** `commit_hour_utc` (`0..23`), `commit_day_of_week` (`0=Mon..6=Sun`), `is_weekend`, `days_since_prev_repo_commit`, `repo_hist_commit_count`, `repo_hist_commits_7d`, `repo_hist_commits_30d`.

---

## 4. Temporal Constraints, Leakage Prevention & Missing-Value Policy

1. **Strict `< t_c` Timestamp Batching:** `build_commit_feature_dataset()` groups commits by exact `author_timestamp_epoch = T`. All commits in batch $T$ query frozen developer, file, and repo state strictly from $< T$ before advancing any state trackers with batch $T$.
2. **Point-in-Time Defect Confirmation:** A prior commit counts toward `author_prev_bug_inducing_count` or `file_prev_bug_inducing_*` at $t_c$ **only** when its confirming accepted SZZ fix commit timestamp satisfies $t_{\text{fix}} < t_c$. Future bug fixes ($t_{\text{fix}} \ge t_c$) and future SZZ labels never leak backward. Similarly, `file_prior_bug_fix_*` counts only verified bug fixes with $t_{\text{fix}} < t_c$.
3. **Parent-Tree Pre-Commit AST:** Python AST metrics are parsed strictly from `parent_shas[0]` (`previous_path` for renames). Newly added files (`status == "added"`) and unsupported file types (Markdown, JS/TS, YAML, binary) never receive fabricated `0` AST counts — when `ast_py_files_analyzed == 0`, all `9` AST complexity metrics remain `null`.
4. **Honest Missingness (Never Fabricated):**
   - `days_since_prev_repo_commit`: `1` null (`0.01%`, initial repository commit).
   - `author_days_since_prev_commit`: `920` nulls (`11.23%`, first-time contributor commits).
   - `file_days_since_last_mod_{min,mean}`, `file_hist_avg_churn_{mean,max}`: `692` nulls (`8.45%`, commits touching only brand-new files).
   - `ast_*` complexity counts: `6,848` nulls (`83.59%`, commits without pre-existing Python changes); `ast_{avg,max}_function_length_*`: `7,240` nulls (`88.38%`, also null when pre-existing Python files contain zero functions, e.g. `__init__.py` exports).

---

## 5. FastAPI Dataset Execution & Observed Statistics

Command executed (from `backend/`):
```powershell
.\.venv\Scripts\python.exe scripts/build_features.py --repo-id fastapi
```

### Dataset Summary & Sample Observed Ranges (`feature_quality_summary.json`)

| Metric / Feature | Non-Null Count | Observed Range / Value | Mean |
| --- | ---: | --- | ---: |
| Total feature records | `8,192` | `70` positive (`1`), `6,732` proxy negative (`0`), `1,390` `unknown` | — |
| `files_changed` | `8,192` | `0` .. `1,855` | `4.236` |
| `total_churn` | `8,192` | `0` .. `66,820` | `156.039` |
| `author_prev_commit_count` | `8,192` | `0` .. `2,353` | `693.935` |
| `author_prev_bug_inducing_count` | `8,192` | `0` .. `48` | `3.576` |
| `file_prev_changes_sum` | `8,192` | `0` .. `13,057` | `1,139.303` |
| `file_prior_bug_fix_sum` | `8,192` | `0` .. `205` | `0.899` |
| `file_change_entropy` | `8,192` | `0.0` .. `1.0` | `0.196` |
| `directory_change_entropy` | `8,192` | `0.0` .. `1.0` | `0.156` |
| `developer_change_entropy` | `8,192` | `0.0` .. `1.0` | `0.428` |
| `ast_py_files_analyzed` | `8,192` | `0` .. `671` | `1.088` |
| `ast_function_count_sum` | `1,344` | `0` .. `1,925` | `45.271` |
| `ast_max_nesting_depth_max` | `1,344` | `0` .. `11` | `3.676` |
| `repo_hist_commits_30d` | `8,192` | `0` .. `411` | `122.736` |

### Generated Artifacts (`backend/data/processed/fastapi/features/`)

| Artifact | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `commit_features.jsonl` | `21,545,979` | `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47` |
| `feature_schema.json` | `20,452` | `735f68b9cc6decb9f49178c8780ebc2e2381c3a7b0de928f7f2c762a94cfa9d3` |
| `feature_quality_summary.json` | `16,337` | `ade4bef45de8ce1277606d3b8d152243d8bc09c499f1d8641de3c3fb8bd2b56d` |
| `feature_build_manifest.json` | Manifest | Records input SHA-256 checksums, upstream manifests, and above outputs |

---

## 6. Validation & Test Verification

- **Feature Quality Validator (`validate_feature_dataset`):** `passed: true`, `leakage_checks_passed: true`, `invalid_value_count: 0`, `error_count: 0`, `warning_count: 0`. Verified zero duplicate SHAs, strict chronological ordering, zero negative counts or `NaN`/`Inf` floats, zero fabricated AST scores on unsupported/new commits, and zero pre-confirmation defect leakage.
- **Complete Backend Test Suite (`pytest -v` in `backend/`):** `29 passed, 3 warnings in 20.61s` (`0` failures, `0` skipped tests; includes `5` new Phase 8.5 tests in `tests/test_feature_engineering.py` proving same-timestamp isolation, rename continuity, parent-only AST, and bit-for-bit identical prefix features when future bug fixes/labels are appended).

---

## 7. Known Limitations

1. **High AST Null Rate (`83.59%`):** Reflects FastAPI's large volume of documentation, translation Markdown, CI, dependency, and brand-new-file commits where pre-existing Python source AST does not exist (`ast_py_files_analyzed == 0`). Downstream scikit-learn/XGBoost training pipelines must apply missing-value indicators + training-fold median imputation or native tree missing-value handling rather than global zero-filling.
2. **Author Identity Resolution:** Uses normalized `author_email`; contributors switching Git commit emails across PRs appear as distinct identities until an explicit mailmap is added.
3. **Commit-Time Heuristic Token vs SZZ Labels:** Message tokens (`msg_has_fix_token`, etc.) capture only author-written text available at `t_c`; post-merge PR body edits and squash suffixes remain downstream label/verification artifacts only.
