# PHASE 8.2 — Data Quality Validation Report (`tiangolo/fastapi`)

**Dataset Validated:** `backend/data/raw/fastapi/commits.jsonl`  
**Repository Clone:** `backend/data/raw/fastapi/repo`  
**Provenance Manifest:** `backend/data/manifests/fastapi_git_extract.json`  
**Structured JSON Report:** `backend/data/processed/fastapi_data_quality.json`  
**Validated At (UTC):** `2026-12-06T11:37:23.019625+00:00`  
**Overall Validation Status:** **PASSED** (`0` errors, `10` warnings)

---

## 1. Repository Consistency Checks

| Check | Measured Value | Match Status |
| --- | --- | --- |
| JSONL Commit Count | `8,192` | Match |
| `git rev-list --count HEAD` | `8,192` | Match |
| Provenance Manifest `commit_count` | `8,192` | Match |
| Repository `HEAD` SHA | `0124309edd2a59c8413716739e267c4f4e6e2d14` | Match |
| Provenance Manifest `head_sha` | `0124309edd2a59c8413716739e267c4f4e6e2d14` | Match |
| JSONL SHA-256 (Actual vs. Manifest) | `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3` | Match |

---

## 2. Commit & Changed-File Quality Metrics

| Metric | Value |
| --- | --- |
| Total JSONL Lines | `8,192` |
| Valid JSON Lines | `8,192` |
| Invalid JSON Lines | `0` |
| Total Commits | `8,192` |
| Unique Commits | `8,192` |
| Duplicate Commits | `0` |
| Root Commits (`parent_shas = []`) | `1` |
| Commits with Merge Parents (`len(parent_shas) > 1`) | `13` |
| Commits with No Changed Files (Total) | `23` (`13` merge commits + `10` non-merge empty commits) |
| Commits with Missing/Invalid Timestamps | `0` |
| Commits with Empty Messages | `0` |
| Commits with Binary File Changes | `132` |
| Total Changed-File Records | `34,704` |
| File Status Distribution | `modified: 27,342`, `added: 4,601`, `renamed: 1,452`, `deleted: 1,309` |
| Total Lines Added | `848,002` |
| Total Lines Deleted | `430,267` |
| Non-ASCII UTF-8 Paths / Octal-Escaped Paths | `0` / `0` |
| Earliest Author & Committer Date (UTC) | `2018-12-05T06:56:50+00:00` |
| Latest Author & Committer Date (UTC) | `2026-12-05T12:23:57+00:00` |

---

## 3. Validation Failures & Warnings

### Validation Failures (`error_count = 0`)
None. Every line parsed as valid JSON, all 8,192 commit SHAs and parent SHAs matched 40-character lowercase hexadecimal format with zero duplicates, all author/committer timestamps were valid, all file statuses belonged to `{added, modified, deleted, renamed}`, all line counts were non-negative integers, and no octal-escaped paths appeared.

### Warnings (`warning_count = 10`)
Ten non-merge commits contained zero changed files (`empty_non_merge_commit`), preserved without discarding:
- Line `2695`: `1b00f8ae7821353cc9657797c475e2c0d9acd423`
- Line `4900`: `290191421b44ba675919afb2c4831e03460f83b8`
- Line `5408`: `c21e3371b8c20070c5d79d10f53c11aa55350cef`
- Line `5903`: `a95212565a63c8fdfd75785fd3b88499697e2c02`
- Line `6248`: `94ca8c1e290a9c587608d001d7b1ca76bd570ec8`
- Line `6358`: `0ceacef413f2c6378b7f00db87c9c0b59205afbf`
- Line `6613`: `9f6f25d54c642071ac1c1114789ccad79eec8e78`
- Line `6697`: `f22137346ad15d829278ea544a6be3cbde6a98cd`
- Line `7486`: `4151616681511a7e7425b9927c27bde3c66a1d8b`
- Line `7898`: `e21ba7646a507e409303ef0d2e8d4f0eb388ea55`

*(Additionally, `13` merge commits legitimately report empty `changed_files` because `git log --raw --numstat` omits multi-parent merge diff summaries by default to avoid duplicating parent diffs.)*

---

## 4. Automated Validator Tests & Limitations

### Automated Tests Executed
- `backend/tests/test_data_validator.py`: **`2 passed`** (`test_validator_passes_on_valid_repo_and_computes_metrics`, `test_validator_flags_invalid_records_without_discarding`).
- Command run against real dataset:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m scripts.validate_dataset --commits-jsonl data/raw/fastapi/commits.jsonl --repo-dir data/raw/fastapi/repo --manifest data/manifests/fastapi_git_extract.json --output-json data/processed/fastapi_data_quality.json
  ```

### Known Limitations
1. **Merge Commit File Attribution:** Without `-m`/`--first-parent`, the `13` merge commits in `fastapi` do not expand changed-file lists; downstream feature extraction should decide whether to evaluate merge commits via `--first-parent` diff or exclude pure merge nodes.
2. **Binary File Line Counts:** The `132` commits touching binary assets record `additions=0, deletions=0, is_binary=True`, so raw LOC churn excludes binary byte deltas.
3. **SZZ / Issue Labels Not Yet Applied:** This validation checks structural Git extraction integrity only; GitHub issue acquisition and Refined SZZ labeling have not yet been executed on `tiangolo/fastapi`.
