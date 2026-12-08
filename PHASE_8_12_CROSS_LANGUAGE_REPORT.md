# PHASE 8.12 — Cross-Language Feature Engineering & Model Robustness Report

**Date:** 2026-12-08  
**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Companion Audit:** [PHASE_8_12_CROSS_LANGUAGE_AUDIT.md](file:///d:/ML/ML%20Project-01/PHASE_8_12_CROSS_LANGUAGE_AUDIT.md)

---

## 1. Executive Summary

Phase 8.12 engineered, audited, and empirically evaluated language-agnostic features, modular cross-language structural parsers (Python `ast` + hardened persistent Node/OXC TypeScript & JavaScript AST worker), missingness-indicator robustness ablations, and cross-language models across `fastapi/fastapi` (`Python`), `encode/httpx` (`Python`), `honojs/hono` (`TypeScript`), and `pallets/click` (`Python`, diagnostic-only with `2` SZZ positives).

**Headline Empirical Results:**
1. **Prediction Collapse Root Cause Proven & Resolved:** The baseline 68-feature FastAPI Random Forest collapsed completely on TypeScript `honojs/hono` (`mean_prob = 0.0046`, `median = 0.0000`, `Recall = 0.0000`, `ROC-AUC = 0.6559`, `PR-AUC = 0.1664`). Removing the 12 Python-only AST columns alone (`D2_baseline_drop_python_ast`, 56 features) immediately restored Hono detection (`PR-AUC = 0.3569`, `ROC-AUC = 0.8499`, `Recall = 0.3478`, `Precision = 0.4000`, `mean_prob = 0.1393`), confirming that Python-AST missingness acted as a spurious *"non-code docs -> ~0 risk"* shortcut.
2. **Language-Agnostic Set B Outperforms Structural Set C on Python -> TypeScript Zero-Shot Transfer:** Our 73-feature language-agnostic schema (`lang_agnostic_v1`) achieved the highest overall Python -> TypeScript discrimination (`ROC-AUC = 0.8567`, `PR-AUC = 0.3019 [0.2707, 0.3551]`, `F1 = 0.4230`, `Recall = 0.6196`, `Precision = 0.3211`) and eliminated missingness-indicator dependence (`0.05%` SHAP share on Hono), whereas `lang_aware_v1` (93 features with Python + TypeScript AST parsing covering `69.11%` of Hono commits) yielded `PR-AUC = 0.2482` (`ROC-AUC = 0.8117`, `Recall = 0.5217`). Adding cross-language AST features improved *within-repo* performance (`fastapi` XGBoost `PR-AUC = 0.5593` vs `0.4606` baseline; `hono` XGBoost `PR-AUC = 0.2564` vs `0.2271`), LORO `fastapi` (`PR-AUC = 0.3753`), and LORO `hono` Random Forest (`PR-AUC = 0.3279` vs `0.1073` baseline), demonstrating complementary strengths depending on deployment regime.
3. **Production Model Unmodified:** All 7 baseline SHA-256 checkpoints are preserved bit-identically; automatic experimental promotion remains disabled (`auto_promote_experimental: false`), keeping production pinned to FastAPI `random_forest` (`0.70`, `68` features).

---

## 2. Phase 8.11 Problem Analysis

In Phase 8.11, zero-retrain transfer of the FastAPI `random_forest` baseline flagged **0% of commits** on `honojs/hono` (`mean_p = 0.00539`, `max_p = 0.24474`) despite Hono having a `9.37%` (`184 / 1,964`) defect prevalence. Within `fastapi`, non-Python commits (`5,851 / 6,802`, `86.0%`) were overwhelmingly Markdown documentation/translation PRs (`0.034%` positive rate, `mean_p = 0.00210`) compared to Python code commits (`951` commits, `7.15%` positive rate, `mean_p = 0.19318`). Consequently, the model conflated *"Python AST missingness"* with *"non-code low-risk edit"*.

---

## 3. Original Feature Limitations

- **56 of 68 baseline features** (`commit`, `developer`, `file_history`, `entropy`, `temporal`) are Git/diff agnostic, though lacking diff-hunk density, churn concentration, and language proportions.
- **12 of 68 features** (`Group E: ast_*`) strictly parse `.py`/`.pyi` blobs via Python `ast.parse`, outputting `ast_py_files_analyzed = 0` and `9` `null` metrics for TypeScript, JavaScript, Go, Java, or any non-Python commit.
- `SimpleImputer(add_indicator=True)` added **9 AST missingness indicators** (`68 -> 83` inputs), reinforcing missing-AST tree shortcuts.

---

## 4. Language Detection Architecture

Implemented in [backend/app/ml/language_detection.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_detection.py):
- **Supported Languages (18 classes):** `Python`, `JavaScript`, `TypeScript`, `Java`, `Go`, `C`, `C++`, `C#`, `PHP`, `Ruby`, `Rust`, `HTML`, `CSS`, `JSON`, `YAML`, `Markdown`, `Shell`, and `Unknown`.
- **Capabilities:** Deterministic extension mapping (including `.d.ts`/`.mts`/`.tsx`), rename path resolution (`previous_path` for pre-commit analysis vs `path` for commit summary), deleted-file tracking, binary exclusion (`is_binary=True`), extensionless filename/shebang recognition (`Gemfile`, `Rakefile`, `.bashrc`, `#!/usr/bin/env python3`, `#!/bin/bash`), mixed-language commit flags, counts/proportions by count and churn, `source_code_file_ratio`, `docs_config_file_ratio`, and `language_entropy`. Never falls back to repo-level guessing (`Unknown` preserved cleanly).

---

## 5. Language-Agnostic Feature Definitions

Implemented in [backend/app/ml/cross_language_features.py](file:///d:/ML/ML%20Project-01/backend/app/ml/cross_language_features.py) and [backend/app/ml/diff_hunk_extractor.py](file:///d:/ML/ML%20Project-01/backend/app/ml/diff_hunk_extractor.py):
- **Commit (22):** additions, deletions, total churn, avg/max file churn, file statuses (`added`, `modified`, `deleted`, `renamed`), `binary_file_count`, directories/extensions affected, merge/parent counts, message lengths, language-neutral message tokens (`_NEUTRAL_TEST_TOKEN_RE` covering `test/spec/vitest/jest/junit/pytest`).
- **Diff Hunks (7):** `changed_line_ratio` (`total_churn / precommit_text_loc`, nullable when `0` pre-commit text lines), `added_deleted_ratio`, streaming `git log --first-parent -m -p --unified=0` `diff_hunk_count`, `avg_diff_hunk_size`, `max_diff_hunk_size`, `files_large_change_count` (`>=100`), `files_large_deletion_count` (`>=50`).
- **Change Distribution (12):** `file_change_entropy`, `directory_change_entropy`, `file_type_entropy`, `language_entropy`, `developer_change_entropy` (`< t_c`), Herfindahl churn concentration (`file_churn_concentration`, `directory_churn_concentration`), `max_file_churn_share`, `source_code_file_ratio`, `docs_config_file_ratio`, `unknown_language_file_ratio`, `is_mixed_language`.
- **Strict `< t_c` History (32):** Developer (`7`), File history (`18`), Temporal cadence (`7`), computed strictly prior to commit batch epoch `t_c`.

---

## 6. Language-Aware Parser Architecture

Implemented modularly under [backend/app/ml/language_parsers/](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/registry.py):
- **Python (`python_stdlib_ast`):** Available (`True`), stdlib `ast.parse`.
- **JavaScript & TypeScript (`node_rolldown_oxc_ast`):** Available (`True`) via persistent hardened Node IPC worker ([ts_ast_worker.mjs](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/ts_ast_worker.mjs), [ts_js_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/ts_js_parser.py)) wrapping workspace `rolldown` OXC AST parser (`ts`, `tsx`, `js`, `jsx`, `mjs`, `cjs`). Validated for malformed syntax rejection, `2 MB` size bounds, queue-based execution timeouts (`timeout_seconds`), crash auto-recovery, and thread-safe concurrency.
- **Java & Go (`java_optional_adapter`, `go_optional_adapter`):** Checked cleanly (`available: False` in this offline environment without `javalang`/`tree-sitter`/`go`); emit `status="parser_unavailable"` and `null` structural metrics rather than fake zeros.
- **Structural Commit Coverage Achieved (`phase812_datasets_manifest.json`):** `fastapi` `16.56%` (`0` errors), `httpx` `64.03%` (`1` parse error), `click` `38.35%` (`3` parse errors), **`hono` `69.11%` (`13` parse errors out of `3,033` commits)**.

---

## 7. Experimental Feature Schemas

Saved under `backend/artifacts/experiments/phase_8_12/feature_schemas/`:
- **Feature Set A (`baseline_v1_68`, 68 cols):** Unmodified Phase 8.5 schema.
- **Feature Set B (`lang_agnostic_v1`, 73 cols):** Strictly language-agnostic commit (`22`), diff (`7`), distribution (`12`), `< t_c` history (`32`).
- **Feature Set C (`lang_aware_v1`, 93 cols):** Set B + `7` structural metadata/availability ratios + `13` unified cross-language structural metrics (`loc`, functions, classes, nesting, avg/max function length, conditionals, loops, exceptions, imports, returns, max/mean cyclomatic complexity).
- **Feature Set D (`robustness_ablation_v1`, variants D1–D6):** Tests disabling missingness indicators (`D1`, `D3`, `D4`), dropping Python-only AST (`D2`), dropping parser availability flags (`D5`, 86 cols), and training-only within-language median imputation (`D6`, `WithinLanguageMedianImputer`).

---

## 8. Missing-Feature Investigation (Python FastAPI -> Target Transfer)

Evaluated with retrained Random Forest (threshold frozen on FastAPI validation `max_fpr = 0.30`):

| Target Repo (Pos / N) | Variant | Cols | Miss Rate | Mean / Med P | Pos Pred Rate | Thr | PR-AUC | ROC-AUC | Recall / Prec | F1 | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `hono` (184 / 1,964) | `A_baseline_v1_68` | 68 | 13.7% | 0.0046 / 0.0000 | 0.0% | 0.50 | 0.1664 | 0.6559 | 0.000 / 0.000 | 0.0000 | 0.0921 |
| `hono` (184 / 1,964) | `D1_baseline_no_indicators` | 68 | 13.7% | 0.0074 / 0.0033 | 0.0% | 0.50 | 0.1694 | 0.6982 | 0.000 / 0.000 | 0.0000 | 0.0916 |
| `hono` (184 / 1,964) | **`D2_baseline_drop_python_ast`** | 56 | 0.6% | 0.1393 / 0.0521 | 8.2% | 0.45 | **0.3569** | 0.8499 | 0.348 / **0.400** | 0.3721 | **0.0759** |
| `hono` (184 / 1,964) | **`B_lang_agnostic_v1`** | 73 | 0.5% | 0.1682 / 0.0747 | 18.1% | 0.35 | 0.3019 | **0.8567** | **0.620** / 0.321 | **0.4230** | 0.0843 |
| `hono` (184 / 1,964) | `D3_lang_agnostic_no_indicators` | 73 | 0.5% | 0.1750 / 0.0680 | 16.1% | 0.40 | 0.2960 | 0.8524 | 0.560 / 0.325 | 0.4112 | 0.0874 |
| `hono` (184 / 1,964) | `C_lang_aware_v1` | 93 | 6.5% | 0.1790 / 0.0681 | 18.6% | 0.40 | 0.2482 | 0.8117 | 0.522 / 0.263 | 0.3497 | 0.0973 |
| `hono` (184 / 1,964) | `D4_lang_aware_no_indicators` | 93 | 6.5% | 0.1624 / 0.0582 | 12.9% | 0.45 | 0.2550 | 0.8135 | 0.429 / 0.311 | 0.3607 | 0.0919 |
| `hono` (184 / 1,964) | `D5_lang_aware_drop_parser_flags` | 86 | 6.5% | 0.1750 / 0.0744 | 12.8% | 0.47 | 0.2513 | 0.8141 | 0.380 / 0.279 | 0.3218 | 0.0957 |
| `hono` (184 / 1,964) | `D6_lang_aware_within_lang_imputation` | 93 | 6.5% | 0.1835 / 0.0713 | 12.3% | 0.50 | 0.2525 | 0.8132 | 0.391 / 0.298 | 0.3380 | 0.0992 |
| `httpx` (75 / 1,357) | `A_baseline_v1_68` | 68 | 5.4% | 0.1952 / 0.0676 | 15.3% | 0.50 | 0.2044 | 0.8134 | 0.427 / 0.155 | 0.2270 | 0.1008 |
| `httpx` (75 / 1,357) | `B_lang_agnostic_v1` | 73 | 0.5% | 0.1785 / 0.0691 | 21.0% | 0.35 | 0.2106 | 0.8148 | **0.547** / 0.144 | 0.2278 | 0.0888 |
| `httpx` (75 / 1,357) | **`C_lang_aware_v1`** | 93 | 5.9% | 0.1890 / 0.0604 | 20.3% | 0.40 | **0.2190** | **0.8310** | 0.533 / 0.145 | 0.2279 | 0.0920 |

**Interpretation:** Removing Python AST (`D2`, Set B) breaks the collapse completely; meanwhile, within Python (`httpx`), Set C achieves the highest `PR-AUC` (`0.2190`, `XGBoost = 0.2410`, `ROC-AUC = 0.8417`). Removing `add_indicator=True` on Set C (`D4`) or parser flags (`D5`) slightly improves Hono `PR-AUC` (`0.2550` / `0.2513` vs `0.2482`) and precision (`0.311` vs `0.263`), showing that parser flags carry modest residual noise under cross-language transfer.

---

## 9. Training & Evaluation Methodology

- Unknown (`"unknown"`) commits inside each repository's 180-day tail (`1,390` fastapi, `172` httpx, `1,069` hono, `747` click) were strictly excluded prior to splits.
- All preprocessing (`SimpleImputer`, `StandardScaler`, `WithinLanguageMedianImputer`) and balanced class weights were fit on chronological training partitions only; thresholds were tuned strictly on validation splits (`max_fpr = 0.30`); held-out target repositories and test partitions remained untouched.
- Post-hoc Platt Sigmoid and Isotonic calibrators were fit strictly on validation probabilities and evaluated on untouched targets (`Brier` on `fastapi_to_hono` Set B dropped `0.0843 -> 0.0740` Platt / `0.0756` Isotonic; ECE dropped `0.0751 -> 0.0267`).

---

## 10. Cross-Language & LORO Evaluation Results

Selected comparisons across Python <-> TypeScript transfer and 3-Repo LORO (`phase812_evaluation_summary.json`):

| Direction (Train -> Target) | Target Lang (Pos/N, Prev) | Schema | Best / RF Model | PR-AUC [95% CI] | ROC-AUC | Recall / Prec | F1 / F0.5 | Brier |
|---|---|---|---|---:|---:|---:|---:|---:|
| **Within `fastapi` (test)** | Python (27/1,020, 2.65%) | `baseline_v1_68` | RF / **XGB** | 0.4219 / **0.4606** | 0.9721 / 0.9668 | 0.074 / 0.667 | 0.133 / — | 0.0245 |
| **Within `fastapi` (test)** | Python (27/1,020, 2.65%) | `lang_aware_v1` | **XGB** (RF) | **0.5593** (0.4435) | 0.9753 (**0.9779**) | **0.667** / 0.474 | **0.554** / — | **0.0200** |
| **Within `hono` (test)** | TS (6/295, 2.03%)† | `lang_aware_v1` | **XGB** | **0.2564** | 0.7641 | 0.500 / 0.250 | **0.333** / — | **0.0651** |
| **Py -> TS** (`fastapi` -> `hono`) | TS (184/1,964, 9.37%) | `baseline_v1_68` | RF | 0.1664 [0.140, 0.212] | 0.6559 | 0.000 / 0.000 | 0.000 / 0.000 | 0.0921 |
| **Py -> TS** (`fastapi` -> `hono`) | TS (184/1,964, 9.37%) | `lang_agnostic_v1` | **RF** | **0.3019** [0.271, 0.355] | **0.8567** | **0.620** / 0.321 | **0.423** / 0.355 | 0.0843 |
| **Py -> TS** (`fastapi+httpx` -> `hono`, LORO) | TS (184/1,964, 9.37%) | `baseline_v1_68` | RF | 0.1073 [0.095, 0.131] | 0.5432 | 0.000 / 0.000 | 0.000 / 0.000 | 0.0922 |
| **Py -> TS** (`fastapi+httpx` -> `hono`, LORO) | TS (184/1,964, 9.37%) | `lang_aware_v1` | **RF** | **0.3279** [0.276, 0.405] | 0.8143 | 0.283 / **0.400** | 0.331 / **0.369** | 0.0915 |
| **TS -> Py** (`hono` -> `fastapi`) | Py (70/6,802, 1.03%) | `lang_agnostic_v1` | **XGB** (RF) | **0.3108** [0.232, 0.434] | 0.9527 | 0.343 / **0.511** | **0.410** / **0.465** | **0.0091** |
| **TS -> Py** (`hono` -> `fastapi`) | Py (70/6,802, 1.03%) | `lang_aware_v1` | **RF** | 0.3081 [0.226, 0.402] | **0.9628** | 0.271 / 0.432 | 0.333 / 0.386 | 0.0169 |
| **LORO Excl `fastapi`** (`httpx+hono`) | Py (70/6,802, 1.03%) | `lang_aware_v1` | **XGB** (RF) | **0.3753** (0.3297) | 0.9654 (**0.9691**) | 0.514 / 0.387 (RF) | **0.442** (RF) | **0.0083** |
| **Diagnostic `fastapi` -> `click`†** | Py (2/2,669, 0.07%)† | `lang_agnostic_v1` | RF | 0.0370 [CI N/A] | 0.8560 | 0.500 / 0.013 | 0.024 / 0.016 | 0.0142 |

*†Sparse-positive note: `hono` within-repo test has 6 positives; `pallets/click` has only 2 SZZ positives (<10, bootstrap CIs omitted, diagnostic only).*

---

## 11. Per-Language Metrics Summary

- **TypeScript (`honojs/hono`):** Retrained experimental RF on `lang_agnostic_v1` jumped from `PR-AUC = 0.1073` (LORO baseline) / `0.1664` (single-source baseline) to **`0.3119` (LORO `agnostic`)** and **`0.3279` (LORO `lang_aware`)**, lifting TypeScript Recall from **`0.00` -> `0.62–0.64`** without tuning on Hono.
- **Python (`fastapi`, `httpx`):** Even when trained exclusively on **TypeScript (`hono`)**, both `lang_agnostic_v1` (`PR-AUC = 0.3108` XGB, `0.2699` RF) and `lang_aware_v1` (`PR-AUC = 0.3081` RF, `ROC-AUC = 0.9628`) generalized effectively back to **Python (`fastapi`)**, proving bidirectional cross-language defect risk signal!

---

## 12. SHAP and Feature Stability (`phase812_shap_stability.json`)

- **Language-Agnostic (`lang_agnostic_v1`):** Missingness-indicator SHAP share is negligible (`0.04%` FastAPI, `0.06%` httpx, `0.05%` Hono). Top group shares are `distribution` (`34%–40%`: `source_code_file_ratio`, `docs_config_file_ratio`, `directory_churn_concentration`, `directory_change_entropy`), `commit` (`23%–24%`), and `file_history` (`19%–22%`). Cross-language SHAP stability vs FastAPI is high: **httpx `Spearman rho = 0.9549` (9/10 overlap), Hono `Spearman rho = 0.9674` (8/10 overlap)**.
- **Language-Aware (`lang_aware_v1`):** `structural` accounts for **`36.2%–37.6%`** of total SHAP mass across all three repos (`struct_max_nesting_depth_max`, `struct_cyclomatic_complexity_mean`, `struct_return_count_sum`, `struct_max_function_length_max`), while `structural_meta` stays small (`3.6%–4.4%`). Cross-language rank correlation vs FastAPI is **`0.9665` (httpx, 9/10) and `0.9650` (Hono, 9/10)**, confirming that JS/TS OXC AST extraction harmonizes attribution semantics with Python AST. *(SHAP explains fitted tree behavior and is not causal defect proof.)*

---

## 13. Limitations

1. Only **3 repositories** carry sufficient SZZ positives (`fastapi`, `httpx`, `hono`); `click` remains diagnostic-only (`n_pos = 2`). Generalization to Java/Go remains untested empirically until native Java/Go parsers and labeled Java/Go corpora are added.
2. Python->TS structural transfer (`lang_aware_v1`, `PR-AUC = 0.2482`) still trails `lang_agnostic_v1` (`0.3019`) when training on FastAPI alone due to structural distribution mismatch across languages, whereas multi-repo training (`fastapi+httpx -> hono`, `PR-AUC = 0.3279`) narrows that gap.
3. Within-repo test splits on `httpx` (`1` positive) and `hono` (`6` positives) remain statistically noisy due to historical right-censoring.

---

## 14. Security, Data Integrity & API/UI Isolation

- Added read-only endpoint `GET /api/v1/metrics/cross-language` ([prediction.py](file:///d:/ML/ML%20Project-01/backend/app/api/prediction.py), [metrics_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/metrics_service.py)) backed by `CrossLanguageEvaluationResponse` ([prediction.py](file:///d:/ML/ML%20Project-01/backend/app/schemas/prediction.py)), stripping local filesystem paths (`artifact_path` -> `artifact_filename`) and returning explicit `available: false` when absent.
- Extended [ModelInsightsPage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/ModelInsightsPage.tsx) with modular `<CrossLanguageRobustnessSection />` ([CrossLanguageRobustnessSection.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/CrossLanguageRobustnessSection.tsx)) displaying explicit Production vs. Experimental badges, parser coverage, ablation diagnostics, and sparse-positive caveats.
- Node OXC parser (`ts_js_parser.py`) enforces `2 MB` size caps, null-byte checks, execution timeouts, lock synchronization, and automatic crash recovery. All `backend/data/evaluation/phase_8_12/` and `backend/artifacts/experiments/phase_8_12/` directories remain git-ignored and isolated.

---

## 15. Production Isolation Verification (SHA-256 Checkpoints)

All 7 baseline artifacts and datasets remain bit-identical before and after Phase 8.12 (`baseline_integrity_verification.json`):
- `backend/data/raw/fastapi/commits.jsonl`: `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`
- `backend/data/processed/fastapi/commit_labels.jsonl`: `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080`
- `backend/data/processed/fastapi/features/commit_features.jsonl`: `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47`
- `backend/artifacts/models/feature_columns.json`: `ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167`
- `backend/artifacts/models/model_metadata.json`: `f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c`
- `backend/artifacts/models/selected_model_pipeline.joblib`: `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`
- `backend/artifacts/explainability/global_feature_importance.json`: `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc`

---

## 16. Test Results

- **Backend:** Verified via `.\.venv\Scripts\python.exe -m pytest -v` (`65 passed, 5 warnings in 80.26s` across Phases 8.2–8.11 + 12 new tests in `test_cross_language_parsers.py`, `test_cross_language_features.py`, and `test_cross_language_experiments.py`).
- **Frontend:** Verified inside `frontend/`:
  - `pnpm test --run`: `3` test files, `7 passed` (including [crossLanguageRobustness.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/__tests__/crossLanguageRobustness.test.tsx)).
  - `pnpm run lint`: `0 errors`, `9` pre-existing `set-state-in-effect` warnings.
  - `pnpm run build`: `tsc -b && vite build` passed in `1.89s`.

---

## 17. Recommendations for Phase 8.13

1. Evaluate **`lang_agnostic_v1` (73 features) or multi-repo `lang_aware_v1` ensemble** as the recommended default strategy for external non-Python repositories in an explicit opt-in experimental inference toggle (`experimental_model_id`), keeping the FastAPI production baseline strictly untouched for Python/in-domain commits.
2. Add **tree-sitter Java & Go grammar bindings** alongside labeled Java/Go SZZ evaluation datasets (target `>= 10` repositories across Python, TypeScript/JS, Java, Go) to expand empirical cross-language coverage beyond Python and TypeScript.
3. Add explicit **per-prediction language & domain-shift attribution** in the Commit Intelligence UI showing whether a commit used language-agnostic vs structural AST paths.
