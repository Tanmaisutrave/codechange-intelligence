# PHASE 8.13 — Multi-Language Inference & Parser Expansion Report

**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Tagline:** Smarter Code. Safer Deployments.  
**Date:** 2026-12-08  
**Experimental Isolation Status:** Strictly Opt-In (`auto_promote_experimental = false`). Production FastAPI Random Forest (`baseline_v1_68`, 68 base features / 83 preprocessed inputs, threshold `0.70`, `probability_calibrated = false`) remains active, unmodified, and SHA-256 verified.

---

## 1. Executive Summary

Phase 8.13 operationalized opt-in multi-language commit defect-risk inference across **Python, JavaScript, TypeScript, Java, and Go** while keeping the existing production FastAPI Random Forest pipeline completely untouched:

1. **Java & Go AST Structural Parsers:** Added modular, thread-safe tree-sitter structural parsers ([java_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/java_parser.py), [go_parser.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/go_parser.py), [tree_sitter_base.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/tree_sitter_base.py)) with pinned packages in [requirements.txt](file:///d:/ML/ML%20Project-01/backend/requirements.txt) (`tree-sitter==0.25.2`, `tree-sitter-java==0.23.5`, `tree-sitter-go==0.23.4`) and wired them into [ParserRegistry](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/registry.py).
2. **Real Labeled Java & Go Benchmarks:** Acquired and SZZ-labeled `google/gson` (Java, `2,294` commits, `56` SZZ positives, `1,750` eligible) and `labstack/echo` (Go, `1,976` commits, `124` SZZ positives, `1,522` eligible) under `backend/data/evaluation/phase_8_13/` with `0` tree-sitter parse errors across both repositories ([prepare_phase813_java_go.py](file:///d:/ML/ML%20Project-01/backend/scripts/prepare_phase813_java_go.py)).
3. **Elimination of Cross-Language Prediction Collapse:** Under frozen transfer from FastAPI (`Python`), the original 68-feature baseline (`baseline_v1_68`) collapsed on Go `echo` (`Recall = 0.0`, `positive_prediction_rate = 0.0`, `ROC-AUC = 0.4896`, `PR-AUC = 0.0916`) and nearly collapsed on Java `gson` (`Recall = 0.0179`, `positive_prediction_rate = 0.000571`, `PR-AUC = 0.0590`) and TypeScript `hono` (`Recall = 0.0`, `PR-AUC = 0.1664`). Switching to Phase 8.12/8.13 multi-language schemas eliminated collapse across all three external languages:
   - **Java `gson` (Frozen FastAPI -> Java RF):** PR-AUC improved from **`0.0590`** -> **`0.1247`** (`lang_agnostic_v1`) -> **`0.1541`** (`lang_aware_v1`, `+161%` over baseline); ROC-AUC **`0.6022` -> `0.8502`**; Recall **`0.0179` -> `0.6429`**.
   - **Go `echo` (Frozen FastAPI -> Go RF):** PR-AUC improved from **`0.0916`** -> **`0.2371`** (`lang_agnostic_v1`) / **`0.2343`** (`lang_aware_v1`, `2.56x–2.59x` baseline); ROC-AUC **`0.4896` -> `0.8145` / `0.8040`**; Recall **`0.0` -> `0.2742` / `0.3468`**.
4. **5-Repository / 4-Language LORO Validation:** Across `fastapi` (Py), `httpx` (Py), `hono` (TS), `gson` (Java), and `echo` (Go), 5-repo Leave-One-Repository-Out (LORO) Random Forest reached mean LORO PR-AUC **`0.2799`** (ROC-AUC **`0.8677`**) for `lang_agnostic_v1` and **`0.2883`** (ROC-AUC **`0.8600`**) for `lang_aware_v1`, with `lang_aware_v1` improving LORO PR-AUC specifically on Java (`0.2202 -> 0.2495`), Go (`0.2994 -> 0.3096`), and FastAPI Python (`0.3064 -> 0.3323`).
5. **Opt-In Inference Pipeline, Registry, APIs, & Frontend:** Implemented [multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py), extended [ExperimentalModelRegistry](file:///d:/ML/ML%20Project-01/backend/storage/experimental_registry.py) with SHA-256 & schema checks, registered `8` isolated models in [experimental_registry.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/experimental_registry.json), added `GET /api/v1/experimental/models` and `POST /api/v1/experimental/predict` ([experimental.py](file:///d:/ML/ML%20Project-01/backend/app/api/experimental.py)), and integrated [ExperimentalInferencePanel.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/ExperimentalInferencePanel.tsx) into [CommitIntelligencePage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/CommitIntelligencePage.tsx).

---

## 2. Production Model Preservation & SHA-256 Integrity Verification

Before and after running dataset ingestion, evaluation, model registration, and API/unit test suites, SHA-256 checksums of all baseline production artifacts and datasets were verified in [baseline_integrity_verification.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/reports/baseline_integrity_verification.json):

| Baseline Artifact / Dataset | Verified SHA-256 Digest | Preserved |
|---|---|---|
| `backend/artifacts/models/feature_columns.json` | `ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167` | Yes (`exact match`) |
| `backend/artifacts/models/model_metadata.json` | `f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c` | Yes (`exact match`) |
| `backend/artifacts/models/selected_model_pipeline.joblib` | `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f` | Yes (`exact match`) |
| `backend/artifacts/explainability/global_feature_importance.json` | `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc` | Yes (`exact match`) |
| `backend/data/raw/fastapi/commits.jsonl` | `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3` | Yes (`exact match`) |
| `backend/data/processed/fastapi/commit_labels.jsonl` | `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080` | Yes (`exact match`) |
| `backend/data/processed/fastapi/features/commit_features.jsonl` | `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47` | Yes (`exact match`) |

- Production API routes (`/api/v1/predict`, `/api/v1/analyze`) remain strictly bound to `selected_model_pipeline.joblib` (`random_forest`, `68` base features, threshold `0.70`, `probability_calibrated = false`).
- `auto_promote_experimental` is hardcoded `false` in registry serialization and API responses.

---

## 3. Java & Go Parser Expansion Architecture

### Pinned Dependencies ([requirements.txt](file:///d:/ML/ML%20Project-01/backend/requirements.txt))
- `tree-sitter>=0.23.0,<0.26.0` (verified `0.25.2`)
- `tree-sitter-java>=0.23.0,<0.25.0` (verified `0.23.5`)
- `tree-sitter-go>=0.23.0,<0.25.0` (verified `0.23.4`)

### Thread Safety, Bounds & Graceful Fallback ([tree_sitter_base.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/tree_sitter_base.py))
- Uses thread-local (`threading.local()`) parser instances (`Parser(Language(...))`) and iterative stack DFS (no Python recursion-limit risk).
- Rejects binary null bytes (`\x00`), files exceeding `max_code_bytes = 2 MiB`, AST traversals exceeding `max_ast_nodes = 250,000`, elapsed durations exceeding `timeout_seconds = 3.0s`, and trees with syntax errors (`root.has_error == True`) — returning `status="parse_error"` with `None` metrics (preserving missingness cleanly without fabricating zeros).
- If `tree_sitter` or a grammar wheel is unavailable, `_build_language_obj()` / `_get_thread_parser()` returns `None` without installing packages at runtime, yielding `status="parser_unavailable"` and `None` structural metrics.

### Language AST Mapping & Semantic Differences

| Unified Metric | Python (`ast`) | JS / TS (OXC via Node IPC) | Java (`JavaTreeSitterParser`) | Go (`GoTreeSitterParser`) |
|---|---|---|---|---|
| `function_count` | `FunctionDef`, `AsyncFunctionDef` | Functions, arrow funcs, class methods | `method_declaration`, `constructor_declaration`, `compact_constructor_declaration` | `function_declaration`, `method_declaration`, `func_literal` |
| `class_count` | `ClassDef` | `ClassDeclaration` / `ClassExpression` | `class_declaration`, `interface_declaration`, `enum_declaration`, `record_declaration` | `struct_type`, `interface_type` |
| `conditional_count` | `If`, `IfExp` | `IfStatement`, `ConditionalExpression`, `SwitchStatement` | `if_statement`, `ternary_expression`, `switch_expression` | `if_statement`, `expression_switch_statement`, `type_switch_statement`, `select_statement` |
| `loop_count` | `For`, `AsyncFor`, `While` | `For/In/Of`, `While`, `DoWhile` | `for_statement`, `enhanced_for_statement`, `while_statement`, `do_statement` | `for_statement` |
| `exception_handling_count` | `Try`, `TryStar`, `ExceptHandler`, `Raise` | `TryStatement`, `CatchClause`, `ThrowStatement` | `try_statement`, `try_with_resources_statement`, `catch_clause`, `throw_statement` | `0` (Go idiomatically uses explicit `(T, error)` returns instead of `try/catch`; `defer` is not conflated with exceptions) |
| `import_count` | `Import`, `ImportFrom` | `ImportDeclaration` | `import_declaration` | `import_spec` |
| `return_count` | `Return` | `ReturnStatement` | `return_statement` | `return_statement` |

---

## 4. Multi-Language Benchmark Acquisition & Coverage Statistics

After screening open-source Java and Go projects for `bug`-labeled closed issues, public API availability, and full Git history ([java_go_datasets_manifest.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/benchmarks/java_go_datasets_manifest.json)):
- **Screened & Rejected Go Candidates:** `gofiber/fiber` (`0` closed `bug` issues), `spf13/cobra` (`0` closed `bug` issues), `caddyserver/caddy` (`0` closed `bug` issues), `gin-gonic/gin` (`3` closed `bug` issues), `go-chi/chi` (`1` closed `bug` issue).
- **Screened & Rejected Java Candidates:** `FasterXML/jackson-core` (`0` closed `bug` issues), `square/retrofit` (HTTP 301 moved repository).
- **Selected & Acquired Benchmarks:** `google/gson` (Java, Apache-2.0) and `labstack/echo` (Go, MIT), alongside the four Phase 8.12 repositories (`fastapi`, `httpx`, `hono`, diagnostic `click`):

| Repository | Ecosystem Language | Total Commits | Eligible (`0`/`1`) | SZZ Positives | Unknown Excluded | Prevalence | Structural Parse Commits | Parse Errors | `lang_agnostic` Missing Rate | `lang_aware` Missing Rate | Sufficient (`>= 10` pos) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tiangolo/fastapi` | Python | 8,192 | 6,802 | 70 | 1,390 | 1.03% | 961 (14.1% eligible) | 0 | 0.78% | 13.63% | Yes |
| `encode/httpx` | Python | 1,529 | 1,357 | 75 | 172 | 5.53% | 867 (63.9% eligible) | 1 | 0.46% | 5.94% | Yes |
| `honojs/hono` | TypeScript | 3,033 | 1,964 | 184 | 1,069 | 9.37% | 1,183 (60.2% eligible) | 8 | 0.50% | 6.45% | Yes |
| `google/gson` | Java | 2,294 | 1,750 | 56 | 544 | 3.20% | 1,003 (57.3% eligible) | 0 | 0.70% | 6.98% | Yes |
| `labstack/echo` | Go | 1,976 | 1,522 | 124 | 454 | 8.15% | 1,014 (66.6% eligible) | 0 | 1.05% | 5.86% | Yes |
| `pallets/click` | Python | 3,416 | 2,669 | 2 | 747 | 0.07% | 1,008 (37.8% eligible) | 1 | 2.77% | 11.64% | **No (Diagnostic only)** |

*(Full all-commit tree-sitter parse coverage including `unknown`-labeled commits: `gson` `1,400 / 2,294 = 61.03%` with `0` parse errors; `echo` `1,369 / 1,976 = 69.28%` with `0` parse errors.)*

---

## 5. Cross-Language Evaluation Results ([phase813_evaluation_summary.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/evaluations/phase813_evaluation_summary.json))

### A. Frozen FastAPI (Python) -> Unseen Languages (Random Forest, `max_fpr = 0.30` validation threshold)

| Target Repo (Language) | Schema | PR-AUC | ROC-AUC | Recall | Precision | Brier Score | Positive Pred Rate | Mean Prob | Max Prob | Finding |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `httpx` (Python) | `baseline_v1_68` | 0.2044 | 0.8134 | 0.4267 | 0.1546 | 0.1008 | 15.25% | 0.1952 | 0.8593 | In-language baseline |
| `httpx` (Python) | `lang_agnostic_v1` | 0.2106 | 0.8148 | 0.5467 | 0.1439 | 0.0888 | 21.00% | 0.1785 | 0.9232 | Higher recall |
| `httpx` (Python) | `lang_aware_v1` | **0.2190** | **0.8310** | 0.5333 | 0.1449 | 0.0920 | 20.34% | 0.1890 | 0.8538 | Best frozen Py PR/ROC |
| `hono` (TypeScript) | `baseline_v1_68` | 0.1664 | 0.6559 | **0.0000** | 0.0000 | 0.0921 | **0.00%** | 0.0046 | 0.2364 | **Complete collapse** |
| `hono` (TypeScript) | `lang_agnostic_v1` | **0.3019** | **0.8567** | **0.6196** | **0.3211** | **0.0843** | 18.08% | 0.1682 | 0.8219 | Best frozen TS |
| `hono` (TypeScript) | `lang_aware_v1` | 0.2482 | 0.8117 | 0.5217 | 0.2630 | 0.0973 | 18.58% | 0.1790 | 0.9091 | Collapse avoided |
| `gson` (Java) | `baseline_v1_68` | 0.0590 | 0.6022 | **0.0179** | 1.0000 | 0.0315 | **0.06%** | 0.0080 | 0.5338 | **Near-total collapse** |
| `gson` (Java) | `lang_agnostic_v1` | 0.1247 | 0.8478 | **0.6607** | 0.1250 | 0.0721 | 16.91% | 0.1573 | 0.8622 | Strong recovery |
| `gson` (Java) | `lang_aware_v1` | **0.1541** | **0.8502** | 0.6429 | **0.1364** | 0.0704 | 15.09% | 0.1636 | 0.8652 | **Best frozen Java (+161% PR-AUC)** |
| `echo` (Go) | `baseline_v1_68` | 0.0916 | **0.4896** | **0.0000** | 0.0000 | 0.0805 | **0.00%** | N/R | 0.3766 | **Complete collapse** |
| `echo` (Go) | `lang_agnostic_v1` | **0.2371** | **0.8145** | 0.2742 | 0.2446 | **0.0757** | 9.13% | N/R | 0.8292 | Strong recovery |
| `echo` (Go) | `lang_aware_v1` | 0.2343 | 0.8040 | **0.3468** | **0.2654** | 0.0797 | 10.64% | N/R | 0.7045 | Higher recall & precision |
| `click` (Py, diag.) | `lang_agnostic_v1` | 0.0370 | 0.8560 | 0.5000 | 0.0125 | 0.0142 | 3.00% | N/R | 0.6595 | Diagnostic only (`n_pos=2`) |

### B. 5-Repository / 4-Language LORO Evaluation (Random Forest)

Training on 4 repositories across remaining languages and evaluating on the completely unseen 5th repository:

| Held-Out Repository (Language) | Schema | PR-AUC | ROC-AUC | Recall | Precision | Brier Score | Positive Pred Rate |
|---|---|---:|---:|---:|---:|---:|---:|
| `fastapi` (Python) | `baseline_v1_68` | 0.1518 | 0.9354 | 0.0714 | 0.2174 | 0.0258 | 0.34% |
| `fastapi` (Python) | `lang_agnostic_v1` | 0.3064 | 0.9712 | **0.5000** | 0.3535 | 0.0171 | 1.46% |
| `fastapi` (Python) | `lang_aware_v1` | **0.3323** | **0.9723** | 0.3000 | **0.4118** | **0.0145** | 0.75% |
| `httpx` (Python) | `baseline_v1_68` | 0.1751 | 0.7991 | 0.2533 | **0.1979** | **0.0877** | 7.07% |
| `httpx` (Python) | `lang_agnostic_v1` | **0.2088** | 0.8066 | **0.3867** | 0.1801 | 0.1223 | 11.86% |
| `httpx` (Python) | `lang_aware_v1` | 0.2009 | **0.8163** | 0.3733 | 0.1772 | 0.1221 | 11.64% |
| `hono` (TypeScript) | `baseline_v1_68` | 0.3636 | 0.8500 | 0.4076 | 0.3866 | **0.1008** | 9.88% |
| `hono` (TypeScript) | `lang_agnostic_v1` | **0.3646** | **0.8618** | 0.4457 | **0.3905** | 0.1024 | 10.69% |
| `hono` (TypeScript) | `lang_aware_v1` | 0.3492 | 0.8323 | **0.5000** | 0.3297 | 0.1082 | 14.21% |
| `gson` (Java) | `baseline_v1_68` | 0.1906 | **0.8693** | 0.3929 | 0.1341 | **0.0865** | 9.37% |
| `gson` (Java) | `lang_agnostic_v1` | 0.2202 | 0.8672 | 0.5179 | 0.1374 | 0.0915 | 12.06% |
| `gson` (Java) | `lang_aware_v1` | **0.2495** | 0.8579 | **0.5714** | **0.1592** | 0.1033 | 11.49% |
| `echo` (Go) | `baseline_v1_68` | 0.2735 | 0.8118 | 0.3710 | 0.2659 | 0.1036 | 11.37% |
| `echo` (Go) | `lang_agnostic_v1` | 0.2994 | **0.8318** | 0.2581 | **0.3678** | **0.0896** | 5.72% |
| `echo` (Go) | `lang_aware_v1` | **0.3096** | 0.8215 | **0.3871** | 0.3097 | 0.0909 | 10.18% |

- **Aggregate 5-Repo LORO Means (Random Forest):**
  - `lang_agnostic_v1`: Mean PR-AUC **`0.2799`**, Mean ROC-AUC **`0.8677`**, Mean Recall **`0.4216`**, Mean Precision **`0.2859`**, Mean Brier **`0.0846`**.
  - `lang_aware_v1`: Mean PR-AUC **`0.2883`**, Mean ROC-AUC **`0.8600`**, Mean Recall **`0.4264`**, Mean Precision **`0.2775`**, Mean Brier **`0.0878`**.

### C. Within-Repository Temporal Splits (`gson` Java & `echo` Go — Cautionary Sparse Tail Note)

- On **Java `gson`** (`2008-09`–`2026-06`; test window `2023-10`–`2026-06`, `262` commits, **`5` positives < 10**): Random Forest PR-AUC reached **`0.3217`** (`ROC-AUC = 0.9346`) with `lang_aware_v1` vs `0.1498` (`ROC-AUC = 0.8887`) for `lang_agnostic_v1` and `0.1059` (`ROC-AUC = 0.8638`) for `baseline_v1_68`.
- On **Go `echo`** (`2015-03`–`2026-05`; test window `2022-03`–`2026-05`, `228` commits, **`2` positives < 10** because older SZZ-confirmed bugs dominate the `2015–2019` train split [`111` positives]): within-repo chronological test estimates carry explicit high sampling variance warnings (`PR-AUC = 0.0340`, `ROC-AUC = 0.7168` for `lang_aware_v1` RF), making full-corpus LORO (`124` Go positives) the reliable evaluation benchmark for Go.

---

## 6. Consolidated Phase 8.13 Experimental Model Registry

Stored strictly at [experimental_registry.json](file:///d:/ML/ML%20Project-01/backend/artifacts/experiments/phase_8_13/experimental_registry.json) with models under `backend/artifacts/experiments/phase_8_13/models/`. Every model carries `model_version="0.13.0-exp"`, `supported_languages`, `training_repositories`, `training_time_range`, `validation_metrics`, `evaluation_metrics`, `evaluation_dataset_identifiers`, `selected_threshold`, `calibration_status="uncalibrated"`, `artifact_sha256`, `experimental_status="experimental_opt_in"`, and `is_production_default=false`:

| Model ID | Schema Version | Threshold | Artifact SHA-256 Prefix | Role |
|---|---|---:|---|---|
| `exp-p813-multilang_5repo-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` | `0.6396` | `2eae1593312b` | 5-repo / 4-lang RF (no AST deps) |
| `exp-p813-multilang_5repo-lang_aware_v1-random_forest` | `lang_aware_v1` | `0.6492` | `7e0587eb0f10` | 5-repo / 4-lang RF + multi-lang AST |
| `exp-p813-loro_excl_hono-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` | `0.6000` | `74e18b11c33f` | Held-out TS LORO RF |
| `exp-p813-loro_excl_hono-lang_aware_v1-random_forest` | `lang_aware_v1` | `0.5500` | `f5aebb64c684` | Held-out TS LORO AST RF |
| `exp-p813-loro_excl_gson-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` | `0.5500` | `a9e5a510e51e` | Held-out Java LORO RF |
| `exp-p813-loro_excl_gson-lang_aware_v1-random_forest` | `lang_aware_v1` | `0.5728` | `93a8ef0e9ce5` | Held-out Java LORO AST RF |
| `exp-p813-loro_excl_echo-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` | `0.6000` | `3d27b0928b6e` | Held-out Go LORO RF |
| `exp-p813-loro_excl_echo-lang_aware_v1-random_forest` | `lang_aware_v1` | `0.5000` | `88a2411dff74` | Held-out Go LORO AST RF |

---

## 7. Opt-In Inference Pipeline, API Endpoints, Security & Frontend Workflow

1. **Inference Parity & Zero Leakage ([multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/app/ml/multi_language_inference.py)):**
   - Reconstructs developer, file, and temporal trackers strictly from commits with `author_timestamp_epoch < target_commit.author_timestamp_epoch` and SZZ confirmations strictly `< target_commit.author_timestamp_epoch`.
   - Verifies exact feature width (`73` vs `93` matching the pipeline's `SimpleImputer.n_features_in_`), preserves `None` -> `NaN` for unavailable/unparseable AST features without zero fabrication, and flags `inadequate_feature_coverage = true` + descriptive `quality_warnings` when local `.git` is missing or source code files in `lang_aware_v1` had `0` pre-commit AST parses.
2. **Sanitized & Validated Experimental API ([experimental.py](file:///d:/ML/ML%20Project-01/backend/app/api/experimental.py), [experimental_prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/experimental_prediction_service.py)):**
   - `GET /api/v1/experimental/models`: Strips raw filesystem `artifact_path` values (`artifact_filename` only), exposes runtime `parser_capabilities`, `supported_schemas`, and `auto_promote_experimental=false`.
   - `POST /api/v1/experimental/predict`: Validates `repository_id` (`400`), `commit_sha`, model existence (`404`), `feature_schema_version` compatibility (`422`), repository readiness (`409`), and verifies artifact path containment inside `artifacts/experiments/phase_8_13` + live SHA-256 checksum match before `joblib.load()` (`503` on mismatch/corruption).
3. **Frontend Integration ([ExperimentalInferencePanel.tsx](file:///d:/ML/ML%20Project-01/frontend/src/components/app/ExperimentalInferencePanel.tsx), [CommitIntelligencePage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/CommitIntelligencePage.tsx)):**
   - Added an explicit **Opt-In Experimental Multi-Language Inference** panel below the production commit prediction card without altering the default `POST /api/v1/analyze` production workflow.
   - Displays schema compatibility filter (`lang_agnostic_v1` / `lang_aware_v1`), risk score, threshold comparison, calibration honesty note (`uncalibrated`), per-language commit file composition badges, AST parser coverage metrics, missingness count, `inadequate_feature_coverage` alert banner, and training/LORO context.

---

## 8. Verification & Test Suite Evidence

- **Full Backend Test Suite (`pytest -v`):** **`69 passed, 0 failed`** (`5` third-party/deprecation warnings, `83.42s`), including:
  - [test_cross_language_parsers.py](file:///d:/ML/ML%20Project-01/backend/tests/test_cross_language_parsers.py): Java (`JavaTreeSitterParser`), Go (`GoTreeSitterParser`), unavailable fallback, malformed syntax handling, AST node/size bounds, and mixed `ParserRegistry` extraction.
  - [test_multi_language_inference.py](file:///d:/ML/ML%20Project-01/backend/tests/test_multi_language_inference.py): Mixed Java+Go history/leakage isolation, binary exclusion, registry SHA-256 verification, schema enforcement, and path confinement.
  - [test_experimental_api.py](file:///d:/ML/ML%20Project-01/backend/tests/test_experimental_api.py): Empty/populated `/api/v1/experimental/models` sanitization (`artifact_path` stripped), `/api/v1/experimental/predict` on Python+TS+Java+Go commits (`93` vs `73` features), newly added source coverage warning, `422`/`404`/`400` error handling, `503` tampered checksum rejection, and intact production `/api/v1/predict` regression check.
- **Frontend Verification (`frontend/`):**
  - `pnpm test --run` (`vitest`): **`4 test files passed (4)`, `10 tests passed (10)`**, covering [experimentalInference.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/__tests__/experimentalInference.test.tsx) (`3` tests) and updated [multiRepo.test.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/__tests__/multiRepo.test.tsx).
  - `pnpm run lint` (`oxlint`): **`0` errors** (`11` pre-existing React effect warnings).
  - `pnpm run build` (`tsc -b && vite build`): Exited `0` (`built in 1.76s`).

---

## 9. Honest Limitations & Future Work

1. **Calibration Remains `uncalibrated`:** Phase 8.13 registered tree-vote Random Forest risk scores (`uncalibrated`) suitable for cross-language risk ranking; calibrated multi-language probabilities (e.g., validation-split Platt/isotonic calibration across balanced language cohorts) remain future experimental work.
2. **Additional Language Coverage:** C, C++, C#, PHP, Ruby, and Rust are detected at the file-extension level and scored cleanly by `lang_agnostic_v1`, while structural AST parsers for those languages are not yet installed (correctly returning `parser_unavailable` / `null` AST metrics).
3. **Production Deployment Stays Pinned:** Neither Phase 8.12 nor Phase 8.13 models are promoted to production (`auto_promote_experimental = false`). Any future promotion would require dedicated calibration, SHAP parity across multi-language schemas, and explicit human governance approval.
