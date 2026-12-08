# PHASE 8.13 — Multi-Language Inference & Parser Expansion Audit

**Date:** 2026-12-08  
**Project:** CodeChange Intelligence — *Predict. Explain. Prevent.*  
**Scope:** Complete Step 1 architecture audit, experimental model verification, parser requirement check, API contract review, and proposed implementation plan prior to modifying code or adding Java/Go parsers.

---

## 1. Existing Architecture Verification

1. **Experimental Feature Schemas & Ordering ([cross_language_features.py](file:///d:/ML/ML%20Project-01/backend/app/ml/cross_language_features.py)):**
   - **Production Set A (`baseline_v1_68`, 68 cols):** Unmodified Phase 8.5 schema (`FEATURE_SCHEMA_DEFINITIONS`).
   - **Experimental Set B (`lang_agnostic_v1`, 73 cols):** Strict language-agnostic features across `commit` (`22`), `diff` (`7`), `distribution` (`12`), and `< t_c` history (`32`: developer `7`, file_history `18`, temporal `7`).
   - **Experimental Set C (`lang_aware_v1`, 93 cols):** Exact prefix match with Set B (`cols[:73] == lang_agnostic_v1`) plus `7` structural metadata/availability ratios and `13` unified pre-commit AST measurements.
   - *(Critical note for online inference parity)*: `extract_diff_hunk_stats_for_commit(repo_dir, commit_sha)` in [diff_hunk_extractor.py](file:///d:/ML/ML%20Project-01/backend/app/ml/diff_hunk_extractor.py) already extracts per-commit diff hunks (`--first-parent -m -p --unified=0`), ready to power online multi-language inference without re-reading full repo history!
2. **Language Detection ([language_detection.py](file:///d:/ML/ML%20Project-01/backend/app/ml/language_detection.py)):**
   - Handles all 18 classes (`Python`, `JavaScript`, `TypeScript`, `Java`, `Go`, `C`, `C++`, `C#`, `PHP`, `Ruby`, `Rust`, `HTML`, `CSS`, `JSON`, `YAML`, `Markdown`, `Shell`, `Unknown`), renames (`previous_path` for pre-commit analysis), deletions, binary exclusion, extensionless special filenames/shebangs, mixed-language detection, counts/proportions by count and churn, and `language_entropy`.
3. **Structural Parsers ([language_parsers/](file:///d:/ML/ML%20Project-01/backend/app/ml/language_parsers/registry.py)):**
   - **Python (`python_stdlib_ast`):** Available (`True`), stdlib `ast`.
   - **JavaScript & TypeScript (`node_rolldown_oxc_ast`):** Available (`True`), persistent hardened Node IPC worker using workspace `rolldown` OXC AST.
   - **Java (`java_optional_adapter`) & Go (`go_optional_adapter`):** Currently return `parser_unavailable` (`is_available() == False`) and `null` structural metrics because `tree_sitter`, `tree_sitter_java`, `tree_sitter_go`, and `javalang` are not installed in `backend/.venv` (`go` binary also absent on PATH; `javac`/`java` present).
4. **Production Inference Pipeline ([inference_builder.py](file:///d:/ML/ML%20Project-01/backend/ml/features/inference_builder.py), [prediction_service.py](file:///d:/ML/ML%20Project-01/backend/app/services/prediction_service.py)):**
   - Strictly loads `artifacts/models/selected_model_pipeline.joblib` (`random_forest`, `68` base features -> `83` transformed inputs, threshold `0.70`, `probability_calibrated = False`).
   - Reuses `_resolve_commit_record()` and `resolve_repository_paths()` cleanly across both baseline (`fastapi`) and onboarded external repositories while maintaining `validate_repo_id()`, `validate_commit_sha()`, path-traversal protection (`resolve_safe_subpath()`), and `AnalysisHistoryStore`.
5. **Frontend Commit Analysis Flow ([CommitIntelligencePage.tsx](file:///d:/ML/ML%20Project-01/frontend/src/pages/app/CommitIntelligencePage.tsx)):**
   - Uses `POST /api/v1/analyze` for production predictions, displays `ML Risk Probability`, tier badge, threshold comparison, `Domain Validity Warning`, changed files, and `Explain This Prediction with SHAP`. Notice there is currently no opt-in experimental prediction selector or endpoint.

---

## 2. Available Experimental Models & Compatibility Verification

Direct inspection of `backend/artifacts/experiments/phase_8_12/experimental_registry.json` confirms **10 verified experimental models** (all `is_production_default: false`, `auto_promote_experimental: false`, SHA-256 verified on disk):

| Experimental Model ID | Schema (`base` / `clf_in`) | Threshold | Calibration | Eval Target (`PR-AUC` / `ROC-AUC`) | Disk & Checksum |
|---|---|---:|---|---|---|
| `exp-p812-py_fastapi_to_ts_hono-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` (`73` / `80`) | `0.35` | `uncalibrated` | `hono` TS (`0.3019` / `0.8567`) | Verified (`sha_ok=True`) |
| `exp-p812-py_fastapi_to_ts_hono-lang_aware_v1-random_forest` | `lang_aware_v1` (`93` / `114`) | `0.40` | `uncalibrated` | `hono` TS (`0.2482` / `0.8117`) | Verified (`sha_ok=True`) |
| `exp-p812-py_cohort_to_ts_hono-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` (`73` / `80`) | `0.40` | `uncalibrated` | `hono` TS (`0.3119` / `0.8495`) | Verified (`sha_ok=True`) |
| `exp-p812-py_cohort_to_ts_hono-lang_aware_v1-random_forest` | `lang_aware_v1` (`93` / `114`) | `0.5657` | `uncalibrated` | `hono` TS (`0.3279` / `0.8143`) | Verified (`sha_ok=True`) |
| `exp-p812-ts_hono_to_py_fastapi-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` (`73` / `80`) | `0.453` | `uncalibrated` | `fastapi` Py (`0.2699` / `0.9487`) | Verified (`sha_ok=True`) |
| `exp-p812-ts_hono_to_py_fastapi-lang_aware_v1-random_forest` | `lang_aware_v1` (`93` / `114`) | `0.5717` | `uncalibrated` | `fastapi` Py (`0.3081` / `0.9628`) | Verified (`sha_ok=True`) |
| `exp-p812-loro_excl_fastapi-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` (`73` / `80`) | `0.3553` | `uncalibrated` | `fastapi` LORO (`0.2896` / `0.9554`) | Verified (`sha_ok=True`) |
| `exp-p812-loro_excl_fastapi-lang_aware_v1-random_forest` | `lang_aware_v1` (`93` / `114`) | `0.45` | `uncalibrated` | `fastapi` LORO (`0.3297` / `0.9691`) | Verified (`sha_ok=True`) |
| `exp-p812-loro_excl_httpx-lang_agnostic_v1-random_forest` | `lang_agnostic_v1` (`73` / `80`) | `0.50` | `uncalibrated` | `httpx` LORO (`0.1521` / `0.7911`) | Verified (`sha_ok=True`) |
| `exp-p812-loro_excl_httpx-lang_aware_v1-random_forest` | `lang_aware_v1` (`93` / `114`) | `0.5424` | `uncalibrated` | `httpx` LORO (`0.1602` / `0.7995`) | Verified (`sha_ok=True`) |

**Transformation & Missingness Compatibility:** Every Phase 8.12 `.joblib` artifact embeds its fitted `SimpleImputer(strategy="median", add_indicator=True)` + `RandomForestClassifier` inside a single `Pipeline`, so supplying `raw_dict_to_matrix(features, schema_columns)` (`1 x 73` or `1 x 93`) applies exact training-only imputation and indicator flags identically at inference time!

**Gaps Identified for Step 5:**
1. Current `experimental_registry.json` lacks `supported_languages`, `training_time_range`, `validation_metrics`, `evaluation_dataset_identifiers`, `model_version`, and `experimental_status`. Phase 8.13 will construct a dedicated consolidated Phase 8.13 registry (`backend/artifacts/experiments/phase_8_13/experimental_registry.json`) registering existing/new models with ALL required metadata fields and strict SHA-256 verification before `.joblib` loading.
2. Notice the 5 Phase 8.11 models in `artifacts/experiments/experimental_registry.json` use the old `68`-feature schema (`phase_8_5_v1_68cols`); our multi-language service will cleanly expose schema compatibility (`lang_agnostic_v1` & `lang_aware_v1` models for Phase 8.13 multi-language inference).

---

## 3. Parser Requirements & Tree-Sitter Expansion Plan

1. **Dependencies Needed (`tree-sitter`, `tree-sitter-java`, `tree-sitter-go`):**
   - Currently absent from `backend/.venv` and `backend/requirements.txt`.
   - Step 2 will verify compatible wheel versions cleanly via `pip` (`tree-sitter`, `tree-sitter-java`, `tree-sitter-go`) and pin compatible ranges in `backend/requirements.txt`, while **never installing packages at runtime**.
   - Every parser module will catch `ImportError` / initialization failures cleanly and return `status="parser_unavailable"` with `null` structural metrics if optional tree-sitter libraries are absent.
2. **Modular Architecture (`backend/app/ml/language_parsers/`):**
   - `tree_sitter_base.py`: Safe thread-local parser initializer, UTF-8 byte-cap protection (`2 MB`), parse timeout guard, syntax error / `ERROR` / `MISSING` tree node inspection (`root_node.has_error`), iterative AST traversal (avoids recursion-depth crashes on deeply nested files!), and clean unified metric extraction.
   - `java_parser.py`: `JavaTreeSitterParser` (`method_declaration`, `constructor_declaration`, `class_declaration`, `interface_declaration`, `enum_declaration`, `if_statement`, `ternary_expression`, `switch_expression`/`switch_block_statement_group`, `for_statement`, `enhanced_for_statement`, `while_statement`, `do_statement`, `try_statement`, `catch_clause`, `throw_statement`, `import_declaration`, `return_statement`).
   - `go_parser.py`: `GoTreeSitterParser` (`function_declaration`, `method_declaration`, `func_literal`, `type_declaration`/`struct_type`/`interface_type`, `if_statement`, `expression_switch_statement`, `type_switch_statement`, `select_statement`, `for_statement`, `defer_statement`, `import_declaration`/`import_spec`, `return_statement`; notes Go has `0` `try/catch` exceptions cleanly rather than misclassifying `defer`/error checks, documented honestly in semantic differences!).
   - Register both in `ParserRegistry` cleanly.

---

## 4. Proposed Multi-Language Inference & API Architecture

1. **Isolated Inference Builder (`backend/app/ml/multi_language_inference.py`):**
   - Reuses `_resolve_commit_record()` read-only commit resolution without modifying production `inference_builder.py`.
   - Extracts strict `< t_c` history (`DeveloperHistoryTracker`, `FileHistoryTracker`, `TemporalHistoryTracker`), commit stats, single-commit diff hunks (`extract_diff_hunk_stats_for_commit`), and language-aware structural features (when `lang_aware_v1` is selected; skips structural parsing overhead when `lang_agnostic_v1` is selected or parses language summary cleanly for telemetry!).
   - Validates exact schema width (`73` or `93`), preserves `None` -> `NaN`, verifies `len(features) == imputer.n_features_in_`, verifies artifact SHA-256 checksum on load, and NEVER falls back to the production model.
2. **Opt-In Experimental Endpoints (`backend/app/api/experimental.py` or `prediction.py`):**
   - `GET /api/v1/experimental/models`: Lists registered Phase 8.13 experimental models (sanitized — no local paths), supported schemas, and runtime parser capabilities.
   - `POST /api/v1/experimental/predict`: Validates `repository_id`, `commit_sha`, `experimental_model_id`, and `feature_schema_version` compatibility (`422`/`400`/`404`/`409` on mismatch, unknown ID, or unready repo). Returns prediction score, threshold classification, calibration status, language composition, structural parser coverage, missing feature list/count, evaluation coverage/quality flags, artifact checksum, and explicit experimental non-production warning.
3. **Java & Go Labeled Benchmarks (Steps 7–8):**
   - Screen suitable open-source Java & Go repositories with active `bug` issue labels and full Git history using Phase 8.3/8.11 GitHub acquisition + Refined 180-day SZZ pipeline under `backend/data/evaluation/phase_8_13/`.
   - Run within-repo, Python/TS -> Java/Go frozen transfer, LORO evaluation across Python, TypeScript, Java, and Go (`lang_agnostic_v1` & `lang_aware_v1`), parser coverage & prediction distribution audits, and register any new Phase 8.13 multi-language experimental models strictly under `backend/artifacts/experiments/phase_8_13/`.
4. **Frontend Experimental Analysis Workflow (Step 10):**
   - Add a clearly badged **Opt-In Experimental Multi-Language Inference** panel/tab on `CommitIntelligencePage.tsx` (without altering default `POST /api/v1/analyze` production prediction UX) allowing users to choose repository commit + compatible experimental model + schema (`lang_agnostic_v1` vs `lang_aware_v1`), run `POST /api/v1/experimental/predict`, and inspect language composition, parser coverage, missingness diagnostics, calibration warning, and evaluation context.

---

## 5. Risks & Baseline Integrity Checkpoints

### Risks & Mitigations
1. **Semantic Parser Differences (Java `try/catch` vs Go `if err != nil` vs Python `try/except`):** Identical node counts across languages measure different syntactic constructs; **Mitigation:** Document exact AST node mappings per language and never convert unavailable metrics into zeros.
2. **Tree-Sitter Memory / Recursion Limits on Huge/Minified Files:** **Mitigation:** Keep explicit `2 MB` byte guard, iterative DFS traversal (zero Python recursion stack overflow), parse timeout checks, and `has_error` syntax rejection.
3. **Production Contamination / Auto-Promotion:** **Mitigation:** Entire inference service (`experimental_prediction_service.py`), endpoints (`/api/v1/experimental/*`), registry (`phase_8_13`), and tests verify production `/predict`, `/analyze`, `/metrics`, and 68-feature pipeline remain 100% unchanged.

### Pre-Phase 8.13 Baseline SHA-256 Checkpoints (Verified)
- `backend/data/raw/fastapi/commits.jsonl`: `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`
- `backend/data/processed/fastapi/commit_labels.jsonl`: `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080`
- `backend/data/processed/fastapi/features/commit_features.jsonl`: `2388af7b2e2fae4547758c8b69c416022eb007215083b7324a762e836344df47`
- `backend/artifacts/models/feature_columns.json`: `ba5f5f4406b8ef88b348cdb97e37e124eca3f4763cecd4a3cd351b22dfee0167`
- `backend/artifacts/models/model_metadata.json`: `f3059da12c3765bc615174828ec487e4be97a2e590bf6b2c050b699c4b16d86c`
- `backend/artifacts/models/selected_model_pipeline.joblib`: `5f44a94a32516885261945585086a2f2f001d20cd03aaced49185d05bba7964f`
- `backend/artifacts/explainability/global_feature_importance.json`: `155d680f17b50dff5df2f3824e61e618a5385552e39cc61cf88e42df2b8d7dcc`

---

*End of Step 1 Audit. Pending approval before installing pinned tree-sitter dependencies and implementing Steps 2–14.*
