# Phase 8.4 — SZZ-Based Defect Label Generation Report

## 1. Executive Summary

Phase 8.4 implemented a complete, provenance-tracked Refined SZZ defect labeling pipeline under `backend/ml/labeling/` and executed it end-to-end against the real `fastapi/fastapi` dataset (`8,192` commits, `3,565` issues, `6,708` pull requests).

- **Input integrity verified before execution:** Git extraction (`8,192` commits, HEAD `0124309edd2a59c8413716739e267c4f4e6e2d14`), data quality check (`passed: true`), and complete GitHub acquisition (`pagination_complete: true`, `3,565` issues, `6,708` PRs).
- **Label validation passed:** `passed: true`, `error_count: 0`, `warning_count: 0` across all `8,192` commit labels, `798` evaluated fix candidates, and `726` SZZ traces.
- **Supervised training dataset yield on `fastapi/fastapi`:** `6,802` training-eligible commits (`70` positive `1`, `6,732` proxy negative `0`) and `1,390` `unknown` commits excluded from supervised training.
- **Raw datasets untouched & frontend unchanged:** Raw `commits.jsonl`, `issues.jsonl`, and `pull_requests.jsonl` SHA-256 checksums verified unchanged; no feature engineering or ML training was performed in this phase.

---

## 2. Architecture & Implementation

| Module | Path | Responsibility |
| --- | --- | --- |
| Path & Hunk Filters | `backend/ml/labeling/path_filters.py` | Classifies and filters non-production paths (`documentation`, `test_code`, `generated_or_lockfile`, `non_production_config`, `binary_file`, `invalid_path`) and inspects raw vs `-w --ignore-blank-lines` diffs for cosmetic changes (`whitespace_only`, `comment_only`, `formatting_only`). |
| Bug-Fix Identifier | `backend/ml/labeling/bug_fix_identifier.py` | Evaluates commits against GitHub issues and merged PRs (`merge_commit_sha` + squash-merge `(#PR)` + `Fixes/Closes/Resolves #N`), producing `BugFixingCandidate` records with `verification_status` (`verified`, `uncertain`, `rejected`), `evidence_tier`, causal evidence timestamps, and explicit rationale. |
| Line-Level SZZ Tracer | `backend/ml/labeling/szz_tracer.py` | Executes `git diff -U0 -M -w --ignore-blank-lines` and `git blame --line-porcelain -w -M -C` against `parent_shas[0]` (handling merges, renames via `previous_path`, deleted files, binary safety, addition-only hunks, bulk-change thresholds, chronological constraints, and multi-candidate blame focus). |
| Commit Label Generator | `backend/ml/labeling/label_generator.py` | Produces mutually exclusive 3-state `CommitDefectLabel` (`1` / `0` / `"unknown"`) enforcing the 180-day right-censoring observation window and separating post-commit evidence timestamps from future ML inputs. |
| Label Quality Validator | `backend/ml/labeling/label_validator.py` | Audits all traces, fixing candidates, and labels for SHA validity, duplicate labels, missing provenance/fixing refs, chronological violations, positive/negative conflicts, observation-window violations, invalid confidence tiers, and unexplained rejections. |
| Pipeline CLI | `backend/scripts/run_szz_labeling.py` | End-to-end runner (`run_labeling_pipeline`) producing `verified_bug_fixes.jsonl`, `szz_traces.jsonl`, `commit_labels.jsonl`, `label_quality_summary.json`, and SHA-256 provenance manifests. |
| Automated Tests | `backend/tests/test_szz_pipeline.py` | Real temporary Git repo fixtures and unit tests covering path/hunk filters, fix identification, invalid ref rejection, renames, deletes, binaries, multiple candidates, chronology violations, observation window, conflict/duplicate validation, and full CLI output + manifest checksums. |

---

## 3. Bug-Fixing Commit Identification Strategy

To avoid silent promotion of weak signals (`fix typo`, closed non-bug issues, merged non-bug PRs), `identify_bug_fixing_commits()` requires traceable GitHub + Git provenance:

1. **Verified (`high` tier):** Merged PR matching Git history (`merge_commit_sha` or `(#PR)`) with an explicit `bug` / `regression` label (`merged_pr_explicit_bug_label`) AND/OR commit/PR explicitly referencing a bug-labeled issue via `Fixes`/`Closes`/`Resolves #N` (`explicit_fixing_ref_to_bug_issue`), provided no invalidating/non-bug label excludes it, `parent_shas` is non-empty, `0 < production_file_count <= 25`.
2. **Verified (`medium` tier):** Merged PR carrying a provisional title bug/regression cue without non-bug/invalidating exclusion labels (`merged_pr_title_bug_cue`), touching `1..25` trace-eligible production files.
3. **Uncertain (`low` tier — never blamed into positive `1` labels):** Commit-message fix/bug keywords without GitHub bug provenance (`430` in FastAPI), generic `#N` mentions of bug issues without fixing verbs (`29`), or unlocated PR commit SHAs.
4. **Rejected (recorded reason):** Unmerged provisional bug PRs (`75`), non-bug PR labels (`docs: 81`, `dependencies: 32`, `refactor: 2`), referenced issues lacking bug labels (`29`), invalidating labels (`not a bug`, `invalid`, `duplicate`, `wontfix`), root commits, or zero production files touched (`4`).

---

## 4. SZZ Algorithm, Filtering & Confidence Rules

1. **Diff & Blame Extraction:** For each verified bug-fixing commit, `trace_bug_fixing_commits()` compares `parent_shas[0]` (first parent for merge commits) to `fix_sha` using `git diff -U0 -M -w --ignore-blank-lines`. Renamed files resolve `previous_path`; deleted files trace removed lines in `parent_shas[0]`; binary files and newly added files are excluded with logged categories.
2. **Noise & Bulk Guards:** Cosmetic-only diffs (`whitespace_only`, `comment_only`, `formatting_only`) are filtered out; diffs modifying `> 800` changed production lines are downgraded to `uncertain` (`bulk_mechanical_change`); addition-only hunks modifying zero old lines (`addition_only_hunks_total = 196`) are tracked transparently (`20` addition-only file diffs marked `uncertain`).
3. **Chronological Constraints:** Every blamed commit `c` must exist in `commits.jsonl`, strictly satisfy `c.author_timestamp_epoch < fix.author_timestamp_epoch`, and strictly precede `earliest_evidence_epoch` (`linked_bug_issue_created_at` or `linked_bug_pr_created_at`). Violations are logged as `rejected_chronology` (`19` traces rejected on FastAPI).
4. **Confidence Assignment:**
   - **`high`:** Verified `high`-tier fixing commit modifying `<= 3` production files and blaming `<= 2` distinct candidate commits.
   - **`medium`:** Verified fixing commit blaming `3..5` candidates or backed by `medium`-tier PR title-cue evidence.
   - **`uncertain` (`low`):** Fix blaming `> 5` distinct candidate commits (`11` traces filtered as `ambiguous_multi_candidate_blame`) or missing candidate history. Blamed commits with only uncertain traces become `unknown` rather than `1` or `0`.

---

## 5. Label Taxonomy & Temporal Leakage Protection

| Label | Status / Meaning | Confidence | Supervised Training | Assignment Criteria |
| --- | --- | --- | --- | --- |
| **`1`** | Positive (supported bug-inducing) | `high` or `medium` | Included | `>= 1` accepted SZZ trace from a verified bug-fixing commit passing all chronology and noise filters. |
| **`0`** | Proxy negative (no bug observed) | `proxy_negative` | Included | Complete `>= 180`-day observation window (`commit_timestamp <= snapshot - 180d`), verified issue tracking, zero accepted/uncertain SZZ traces, not an uncertain fix candidate. |
| **`unknown`** | Excluded / uncertain / right-censored | `none` | Excluded (`eligible_for_supervised_training: false`) | `< 180` days old (`908`), uncertain/tangled fix commits (`438`), or implicated only by uncertain SZZ traces (`44`). |

- **Leakage safeguards:** Label provenance timestamps (`observation_end_utc = 2026-12-05T12:23:57+00:00`, `latest_fixing_timestamp_utc`, `earliest_evidence_timestamp_utc`) are strictly isolated inside `provenance` metadata on label records and never enter commit-time feature inputs. No commit can hold both `1` and `0`.

---

## 6. Actual FastAPI Dataset Statistics & Validation Results

Executed command (from `backend/`):
```powershell
.\.venv\Scripts\python.exe scripts/run_szz_labeling.py --repo-id fastapi
```

### Label Distribution & Quality Summary (`backend/data/processed/fastapi/label_quality_summary.json`)

| Metric | Observed Count | Notes |
| --- | ---: | --- |
| Total commits evaluated | `8,192` | `8,192` unique SHAs (`0` duplicates) |
| Positive labels (`1`) | `70` | `49` `high` confidence, `21` `medium` confidence (`~1.03%` of training-eligible commits) |
| Proxy negative labels (`0`) | `6,732` | `proxy_negative` (`>= 180` days elapsed) |
| Unknown labels (`unknown`) | `1,390` | `908` incomplete `<180d` window, `438` uncertain/tangled fix candidates, `44` uncertain SZZ traces |
| Supervised training-eligible (`1` + `0`) | `6,802` | `unknown` commits excluded |
| Total fixing candidates evaluated | `798` | `116` verified (`77` yielded accepted traces, `28` addition-only/untraced, `11` diffuse/rejected), `223` rejected, `459` uncertain |
| Total SZZ trace records emitted | `726` | `137` accepted, `136` uncertain, `19` rejected chronology, `434` rejected filtered |
| Filter breakdown | — | `test_code: 390`, `documentation: 36`, `addition_only_fix: 20`, `ambiguous_multi_candidate_blame: 11`, `new_file_added: 3`, `generated_or_lockfile: 2`, `non_production_config: 1`, `binary_file: 1`, `formatting_only: 1` |
| Validation result | `passed: true` | `error_count: 0`, `warning_count: 0` |

### Generated Artifacts (`backend/data/processed/fastapi/` & `backend/data/manifests/`)

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `verified_bug_fixes.jsonl` | `601,799` | `a875c112d026afc57c053de25c21a96c0e03aece63d1f9c43603e8da23e9655a` |
| `szz_traces.jsonl` | `500,773` | `160d90ec089a31c5725835ce1cd4f3d2d717fe0e476acf243f618ad409ab298b` |
| `commit_labels.jsonl` | `5,877,149` | `5b854420d1e462836b70326b5e13e25b26c4e01fc29dc5e840adddb12fb8c080` |
| `label_quality_summary.json` | `3,519` | `2bc3662e7b8fd07f163679d7f14b9889bcae777a58dd610807b10f96eefbeb06` |
| `fastapi_szz_labeling_manifest.json` | Manifest | Records all parameters and above SHA-256 checksums |

---

## 7. Test Results

- **Command executed (from `backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Result:** `24 passed, 3 warnings in 17.29s` (`0` failures, `0` skipped tests).
- Covers all `19` prior tests (API, extractor, validator, provenance, GitHub acquisition, original `test_szz_labeler.py`) plus `5` new comprehensive fixture/unit tests in `tests/test_szz_pipeline.py`; the 3 warnings are pre-existing Starlette `TestClient` and Pydantic `Field(example=...)` deprecation notices.

---

## 8. Limitations & Potential Label Noise

1. **Low positive prevalence (`70 / 6,802`):** FastAPI has many addition-only fixes (`196` addition-only hunks, `28` untraced verified fixes) and silent/unlabeled fixes (`430` keyword-only commits kept `unknown` rather than fabricated into `1`). Class imbalance must be handled cleanly during model training (class weights / stratified temporal CV / PR-AUC evaluation) without synthetically oversampling SZZ provenance.
2. **Squash-merge granularity:** Almost all FastAPI PRs squash-merge into `master`; multi-hunk fixes touching unrelated files can blame extra commits, mitigated here by `max_candidates_for_confident_blame=5` and `max_fix_files=25`.
3. **Proxy negative assumption:** `0` indicates no traced bug fix within `>= 180` days, not mathematical proof of defect absence.
4. **SZZ addition-only blind spot:** Null checks and missing validation guards that only add lines cannot be attributed by `git blame`.

---

## 9. Recommended Next Phase

**Phase 8.5 — Point-in-Time Feature Engineering & Leakage-Safe Dataset Construction:** Build strictly backward-looking commit, churn, developer-experience, file-risk-history, and dependency-diffusion features computed strictly prior to `commit_timestamp_epoch` (`< t_c`), paired with Phase 8.4 `commit_labels.jsonl` (filtering `eligible_for_supervised_training == true`) using temporal train/validation/test splits.
