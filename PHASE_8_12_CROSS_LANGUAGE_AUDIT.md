# PHASE 8.12 — Cross-Language Feature Engineering & Model Robustness Audit

**Date:** 2026-12-08  
**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Scope:** Complete pre-implementation audit of the existing feature, preprocessing, inference, explainability, and cross-repository pipelines prior to designing and running Phase 8.12 experiments.

---

## 1. Current Architecture Overview

The repository separates FastAPI serving (`backend/app/`) from offline and online ML pipelines (`backend/ml/`):

- **Git Metadata Extraction ([backend/ml/datasets/git_extractor.py](file:///d:/ML/ML%20Project-01/backend/ml/datasets/git_extractor.py)):** Uses `git log --numstat --summary -z` to extract per-commit `ExtractedCommitRecord` metadata and per-file `ChangedFileRecord(path, previous_path, status, additions, deletions, is_binary)`. *Diff hunks (`git log -p`) are not currently extracted.*
- **Offline Feature Pipeline ([backend/ml/features/feature_builder.py](file:///d:/ML/ML%20Project-01/backend/ml/features/feature_builder.py)):** Produces **68 canonical features** in fixed order (`FEATURE_SCHEMA_DEFINITIONS`) across 6 groups (`commit`, `developer`, `file_history`, `entropy`, `ast`, `temporal`). Historical trackers update strictly after each timestamp batch `T` (`< t_c`).
- **Online Inference Builder ([backend/ml/features/inference_builder.py](file:///d:/ML/ML%20Project-01/backend/ml/features/inference_builder.py)):** Replays commits with `author_timestamp_epoch < t_c` and extracts the exact same 68 features for a target commit + `parent_shas[0]` AST.
- **Preprocessing & Training ([backend/ml/preprocessing/dataset_prep.py](file:///d:/ML/ML%20Project-01/backend/ml/preprocessing/dataset_prep.py), [backend/ml/training/trainers.py](file:///d:/ML/ML%20Project-01/backend/ml/training/trainers.py)):**
  - Tree models (`RandomForestClassifier`, `XGBClassifier`): `SimpleImputer(strategy="median", add_indicator=True)`.
  - Linear baseline (`LogisticRegression`): `SimpleImputer(strategy="median", add_indicator=True)` + `StandardScaler()`.
  - For FastAPI's training split, **15 nullable columns** exhibit missingness (`5` recency/churn-history columns + `9` Python AST metric columns + `days_since_prev_repo_commit`), expanding classifier inputs from **68 base features -> 83 transformed features**.
- **SHAP Feature Mapping ([backend/ml/explainability/feature_mapping.py](file:///d:/ML/ML%20Project-01/backend/ml/explainability/feature_mapping.py)):** `build_transformed_feature_mapping()` maps indices `0..67` to base feature names and `68..82` to `<feature>__is_missing` indicators, then sums both into base feature attributions in `aggregate_shap_to_base_features()`.
- **Existing Experimental Isolation:** Phase 8.11 results live under `backend/artifacts/experiments/` via `ExperimentalModelRegistry` (`auto_promote_experimental: false`, `production_default_model: "random_forest"`). Production artifacts remain read-only under `backend/artifacts/models/`.

---

## 2. Complete Inventory of Current 68 Features & Dependencies

| Group | Count | Feature Names | Data Type / Nullability | Extraction Source | Language Dependency |
|---|---:|---|---|---|---|
| **A. Commit** | 21 | `files_changed`, `lines_added`, `lines_deleted`, `total_churn`, `avg_churn_per_file`, `max_file_churn`, `files_added`, `files_modified`, `files_deleted`, `files_renamed`, `directories_affected`, `extensions_affected`, `msg_length`, `msg_word_count`, `msg_has_fix_token`, `msg_has_feat_token`, `msg_has_refactor_token`, `msg_has_docs_token`, `msg_has_test_token`, `is_merge_commit`, `num_parents` | `int`/`float`, non-null | `git log --numstat`, message, DAG | **Mostly Agnostic** *(token `pytest` in `msg_has_test_token` slightly Python-tilted)* |
| **B. Developer History** | 7 | `author_prev_commit_count`, `author_prev_bug_inducing_count`, `author_prev_commits_30d`, `author_prev_commit_freq_per_day`, `author_days_since_prev_commit` *(nullable)*, `author_prev_modified_files_count`, `changed_files_distinct_prev_contributors` | `int`/`float`, 1 nullable | History `< t_c`, SZZ confirmed `< t_c` | **Language-Agnostic** |
| **C. File History** | 18 | `file_prev_changes_{sum,mean,max}`, `file_prev_bug_inducing_{sum,max}`, `file_days_since_last_mod_{min,mean}` *(nullable)*, `file_prev_authors_{mean,max}`, `file_hist_churn_{sum,mean,max}`, `file_hist_avg_churn_{mean,max}` *(nullable)*, `file_hist_change_freq_30d_{sum,max}`, `file_prior_bug_fix_{sum,max}` | `int`/`float`, 4 nullable | File history `< t_c`, verified fixes `< t_c` | **Language-Agnostic** *(relies on SZZ history availability during training/benchmarking)* |
| **D. Entropy** | 3 | `file_change_entropy`, `directory_change_entropy`, `developer_change_entropy` | `float [0,1]`, non-null | Diff churn distribution + history `< t_c` | **Language-Agnostic** *(missing file-type/language entropy & churn concentration)* |
| **E. Python AST** | 12 | Counts: `ast_py_files_analyzed`, `ast_unsupported_or_new_files`, `ast_parse_errors` *(non-null)*. Metrics *(nullable)*: `ast_function_count_sum`, `ast_class_count_sum`, `ast_max_nesting_depth_max`, `ast_avg_function_length_mean`, `ast_max_function_length_max`, `ast_conditional_count_sum`, `ast_loop_count_sum`, `ast_exception_handling_count_sum`, `ast_import_count_sum` | `int`/`float`, **9 nullable** (`null` when `ast_py_files_analyzed == 0`) | `parent_shas[0]` blobs filtered by `.py`/`.pyi` via Python `ast.parse` | **Strictly Python-Specific** (`100%` missing on JS/TS/Go/Java commits) |
| **F. Temporal** | 7 | `commit_hour_utc`, `commit_day_of_week`, `is_weekend`, `days_since_prev_repo_commit` *(nullable)*, `repo_hist_commit_count`, `repo_hist_commits_7d`, `repo_hist_commits_30d` | `int`/`float`, 1 nullable | Author timestamp + repo cadence `< t_c` | **Language-Agnostic** |

### Summary Split of Current 68 Features
- **56 features** (Groups A, B, C, D, F): Extractable from any Git repository regardless of programming language (with `msg_has_test_token` regex including `pytest` alongside generic `test`/`testing`/`coverage`).
- **12 features** (Group E): Strictly tied to Python `ast.parse` on `.py`/`.pyi` parent blobs; completely unavailable (`0` analyzed + `9` `null` metrics) for non-Python commits.

---

## 3. Existing Language Detection Audit

A workspace-wide inspection confirms **no general programming-language detection module exists** in `backend/ml/` or `backend/app/`:
- `ast_features.py` hardcodes `_PYTHON_EXTENSIONS = frozenset({".py", ".pyi"})`. Any other extension, new file, or binary file is collapsed into a single integer counter `ast_unsupported_or_new_files`.
- `repository_onboarding_service.py` infers `"Python"` if `python_ast_supported_commits > 0`, otherwise emits the placeholder string `"Non-Python / Polyglot"`.
- Commit-level language composition, mixed-language commit proportions, and extensionless special filenames (`Makefile`, `Dockerfile`, `Jenkinsfile`, etc.) are completely unmodeled.

---

## 4. Root-Cause Investigation: Why Missing AST Features Collapsed Hono Predictions

Direct inspection of `backend/artifacts/models/random_forest_pipeline.joblib` against `fastapi` (`6,802` eligible commits) and `hono` (`1,964` eligible commits) reveals **three compounding mechanisms**:

1. **Severe Within-FastAPI Confounding Between "Python AST Missingness" and "Non-Code Documentation Commits":**
   - In `fastapi`, `5,851 / 6,802` eligible commits (`86.0%`) have `ast_py_files_analyzed == 0` (mostly Markdown translations, docs, CI, or test additions). Their verified defect rate is **`0.034%` (`pos_rate = 0.00034`)**, whereas commits touching pre-existing Python files (`n = 951`) have a **`7.15%` (`pos_rate = 0.07150`)** defect rate — a **210x target shift inside FastAPI itself**.
   - As a result, FastAPI's Random Forest assigns near-zero predicted risk whenever Python AST metrics are missing:
     - `fastapi` with Python AST (`n = 951`): `mean_p = 0.19318` (`pos_rate = 0.07150`).
     - `fastapi` without Python AST (`n = 5,851`): `mean_p = 0.00210` (`pos_rate = 0.00034`).
2. **Missingness Indicators Amplifying Language-Proxy Splits:**
   - `SimpleImputer(strategy="median", add_indicator=True)` injects **9 AST missingness columns** (`ast_function_count_sum__is_missing` ... `ast_import_count_sum__is_missing`) alongside FastAPI AST medians (e.g., `ast_max_nesting_depth_max = 2.0`, `ast_max_function_length_max = 71.0`, `ast_import_count_sum = 16.0`), producing 83 classifier inputs.
   - Decision trees repeatedly split on `ast_max_nesting_depth_max` (Rank 1 in `global_feature_importance.json`, `mean_abs_shap = 0.0548`, `mean_shap = -0.0240`) and its `__is_missing` flag to immediately route `ast_py_files_analyzed == 0` commits into negative leaf buckets.
3. **Out-of-Distribution Catastrophic Misclassification on TypeScript (`hono`):**
   - On `honojs/hono`, **`100%` of eligible commits (`1,964 / 1,964`) have `ast_py_files_analyzed == 0` and all 9 `ast_*` metrics `null`**, even though these are real TypeScript source-code changes carrying a **`9.37%` (`0.09369`)** bug-inducing prevalence.
   - Triggered by the learned "no Python AST = docs = safe" shortcut, the frozen FastAPI Random Forest outputs **`mean_p = 0.00539`, `median = 0.00000`, `max = 0.24474`**, and **`0%` positives flagged at threshold `0.70`**.

**Important Scientific Caution:** Missing AST features + missingness indicators are clearly a *primary* driver of score collapse on Hono, **but not automatically the sole cause** — `hono` also differs in median commit churn (`17.0` vs FastAPI `2.0`), repository maturity (`repo_hist_commit_count`), label prevalence (`9.37%` vs `0.82%`), and language-specific idioms. Phase 8.12 ablations will isolate these factors empirically before drawing causal conclusions.

---

## 5. Training & Inference Consistency Verification

Verified consistency between training and inference paths:
- `CANONICAL_FEATURE_COLUMNS` (from `ml/features/feature_builder.py`), `backend/artifacts/models/feature_columns.json`, `ml/preprocessing/dataset_prep.py::_records_to_matrix`, and `ml/features/inference_builder.py` all preserve exact 68-column ordering.
- `ml/explainability/feature_mapping.py::build_transformed_feature_mapping` verifies `len(base_feature_columns) == imputer.n_features_in_` and recovers exact `<name>__is_missing` indices dynamically via `imputer.indicator_.features_`.
- **Gap Found for Experimental Multi-Schema Support:** `dataset_prep.py` uses fixed `EXCLUDED_LEAKAGE_AND_META_FIELDS` and hardcoded 68-feature expectations in downstream validators/services (`cross_repo.py` asserts `len(cols) == 68`). Phase 8.12 must parameterize schema validation per versioned schema (`Feature Set A/B/C/D`) cleanly under isolated modules without touching production validators.

---

## 6. Cross-Language Structural Parsing Evaluation

Before selecting dependencies, we audited parser runtimes available in the environment (`python 3.12.10` in `.venv`, `node v26.14.0` + workspace `typescript 7.0.2` in `frontend/node_modules/typescript`):

| Language | Candidate Parser | Environment Availability | Syntax Error Handling | Proposed Integration Strategy |
|---|---|---|---|---|
| **Python** (`.py`, `.pyi`) | Python stdlib `ast` | **Available** (built-in) | Raises `SyntaxError`/`ValueError` -> tracked in `parse_errors`, metrics remain `null` | Reuse `ast.parse` wrapped in modular `PythonStructuralParser` |
| **JavaScript / TypeScript** (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`) | Workspace TypeScript Compiler API (`typescript` `7.0.2` via Node `v26.14.0`) vs. `tree-sitter` | **`typescript 7.0.2` already installed offline in workspace** (`tree-sitter` not installed in `.venv` and sandbox blocks pip network access) | `ts.createSourceFile(..., setParentNodes=true)` preserves `parseDiagnostics`; any parse errors mark parse failure cleanly rather than returning `0` | Implement a persistent `node` IPC worker (`TypeScriptStructuralParser`, analogous to `GitBlobReader`) using `typescript` AST walking for functions, methods, classes, nesting depth, conditionals, loops, try/catch/throw, imports, returns, and complexity |
| **Java** (`.java`) | `tree-sitter-java` / `javalang` | **Not installed** | N/A | Register `JavaStructuralParser` checking optional runtime import; return `parser_available=False` and `null` structural metrics honestly |
| **Go** (`.go`) | `tree-sitter-go` / `go` stdlib `go/parser` | **Not installed** | N/A | Register `GoStructuralParser` probing `tree_sitter_go` or `go` binary; return `parser_available=False` and `null` metrics if absent |
| **Other Languages** (`C/C++/C#/Rust/PHP/Ruby/HTML/CSS/JSON/YAML/MD/Shell`) | N/A in Phase 8.12 parser scope | Config/markup vs source classified cleanly in `language_detection` | Non-target languages skipped cleanly without error or fake `0` AST | Captured accurately in language detection counts, proportions, source vs non-source ratios, and `null` structural features |

---

## 7. Proposed Phase 8.12 Experimental Architecture

All new modules and artifacts will be isolated from production code (`artifacts/models/` and FastAPI `random_forest` threshold `0.70` untouched):

1. **Step 2 — `backend/app/ml/language_detection.py`:**
   - Maps file extensions (handling multi-suffix / case-insensitivity), renames (`previous_path` & `path`), deletions, binary exclusion, and extensionless special filenames (`Dockerfile`, `Makefile`, `Jenkinsfile`, `Procfile`, `CODEOWNERS`, `LICENSE`, etc.) into all 18+ canonical language categories (`Python`, `JavaScript`, `TypeScript`, `Java`, `Go`, `C`, `C++`, `C#`, `PHP`, `Ruby`, `Rust`, `HTML`, `CSS`, `JSON`, `YAML`, `Markdown`, `Shell`, `Unknown`). Also distinguishes `is_source_code` vs docs/config/binary so "docs vs code" is tracked *without* depending on Python AST availability!
   - Tracks per-commit changed file counts by language, byte/churn-weighted and file-count proportions, primary commit language (for mixed commits), and unknown preservation.
2. **Step 3 — `backend/app/ml/cross_language_features.py`:**
   - **A. Commit Characteristics:** additions, deletions, total churn, files changed, avg/max churn per file, added/modified/deleted/renamed/binary file counts, source-code vs docs/config ratios, commit message signals (language-neutral test regex).
   - **B. Diff Characteristics (via streaming `git log -p --unified=0` / target diff hunk extractor):** `changed_line_ratio` (`(add + del) / max(1, pre_commit_loc)` where blob available or `(add - del)` add/del ratio), `added_deleted_ratio`, `diff_hunk_count`, `avg_diff_hunk_size`, `max_diff_hunk_size`, `files_large_change_count` (`churn >= 100`), `files_large_deletion_count` (`deletions >= 50`).
   - **C. Change Distribution & Language Diversity:** directory entropy, file-type entropy, language entropy, Gini/HHI concentration across files and directories, `max_file_churn_share`.
   - **D. Strict `< t_c` Historical Features:** existing file/author/repo trackers preserved with strict temporal isolation (`< t_c`).
3. **Step 4 — `backend/app/ml/language_parsers/`:**
   - Unified `StructuralMetricsResult` + `LanguageParser` protocol (`base.py`, `python_parser.py`, `ts_js_parser.py`, `java_go_stubs.py`, `registry.py`).
   - Common structural outputs: functions, classes, max nesting depth, avg/max function length, conditionals, loops, exception/error handling, imports, returns, cyclomatic proxy, plus explicit tracking of `parsed_files_count`, `parse_failure_count`, `unsupported_files_count`, `parser_available_ratio`, `structural_coverage_ratio`, and `structural_parse_success` (`0/1`). Parse failures and unsupported languages **never** emit `0` for structural complexity metrics.
4. **Steps 5–9 — Versioned Feature Schemas (`Feature Sets A, B, C, D`), Missingness Ablation, Cross-Language Training/Evaluation & SHAP:**
   - **Set A (`baseline_v1_68`)**: Existing 68-feature schema.
   - **Set B (`lang_agnostic_v1`)**: Language-agnostic commit, diff-hunk, entropy/concentration, language-category proportions (`source_code_file_ratio`, `docs_config_file_ratio`, `language_entropy`, etc.), and `< t_c` history (**zero** structural AST features).
   - **Set C (`lang_aware_v1`)**: Set B + cross-language pre-commit structural features (Python `ast` + Node JS/TS AST) + explicit parser coverage & parse-status flags.
   - **Set D (`robustness_ablation_v1`)**: Controlled ablation comparing:
     1. Baseline Set A (`with` missingness indicators vs `without` missingness indicators).
     2. Set A *minus* Python-only AST (`56` features — testing if simply removing Python AST already rescues Hono recall!).
     3. Set B (`lang_agnostic_v1`).
     4. Set C (`lang_aware_v1`: `with` vs `without` missingness indicators; training-only median vs within-language median imputation).
   - **Evaluation Cohort:** `fastapi/fastapi` (`Python`), `encode/httpx` (`Python`), `honojs/hono` (`TypeScript`), and `pallets/click` (`Python`, sparse-positive diagnostic) — testing Within-Repo Chronological, Frozen FastAPI Transfer, Python-to-TypeScript (`{fastapi, httpx} -> hono`), **TypeScript-to-Python (`hono -> fastapi`, `hono -> httpx`)**, and 3-Repo LORO across all three model families (`LogisticRegression`, `RandomForest`, `XGBoost`).
5. **Steps 10–14 — Isolation, API, Frontend, Tests & Report:**
   - Experimental datasets under `backend/data/evaluation/phase_8_12/` (git-ignored) and outputs under `backend/artifacts/experiments/phase_8_12/`.
   - Read-only API `GET /api/v1/metrics/cross-language` + Frontend `Cross-Language Robustness` section on `ModelInsightsPage.tsx` + comprehensive pytest & Vitest suites + `PHASE_8_12_CROSS_LANGUAGE_REPORT.md`.

---

## 8. Key Risks & Baseline Integrity Verification

### Risks Identified & Mitigations
1. **Language-Identity Shortcut Risk:** If `is_python` or parser availability correlates strongly with bug prevalence (`fastapi = 1.03%`, `hono = 9.37%`), models may predict high risk for *every* TypeScript commit. **Mitigation:** Feature-group ablation comparing Set B without language-ID flags, Set C with parser indicators, and per-language prediction calibration/variance reporting in Step 6 & Step 9 SHAP analysis.
2. **Diff Hunk Extraction Latency:** Extracting `-p --unified=0` across `8,192` FastAPI + `6,449` external commits could take minutes if invoked commit-by-commit. **Mitigation:** Single streaming `git log --format=... -p --unified=0` pass per repository using `GitBlobReader`-style streaming parsing.
3. **Production Contamination:** Any accidental mutation of `FEATURE_SCHEMA_DEFINITIONS` or `backend/artifacts/models/` breaks production inference. **Mitigation:** Strict isolation in `backend/app/ml/` and `backend/artifacts/experiments/phase_8_12/`, automated SHA-256 verification before and after execution.

### Pre-Phase 8.12 Baseline SHA-256 Checkpoints (Verified)
- `backend/data/raw/fastapi/commits.jsonl`: `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`
- `backend/data/processed/fastapi/commit_labels.jsonl`: `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080`
- `backend/data/processed/fastapi/features/commit_features.jsonl`: `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47`
- `backend/artifacts/models/feature_columns.json`: `ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167`
- `backend/artifacts/models/model_metadata.json`: `f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c`
- `backend/artifacts/models/selected_model_pipeline.joblib`: `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`
- `backend/artifacts/explainability/global_feature_importance.json`: `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc`

---

*End of Step 1 Audit. Implementation and model training await approval of this proposed cross-language experimental design.*
