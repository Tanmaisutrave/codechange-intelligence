# Phase 8.3 — GitHub Issue & Bug-Fix Data Acquisition Report

## 1. Summary

Phase 8.3 is **COMPLETE** (`retrieval_status: "complete"`, `pagination_complete: true`).

Starting from the previously partial unauthenticated snapshot (`66` issues across `15` pages; `1,200` pull requests across `12` pages), the authenticated acquisition run loaded `GITHUB_TOKEN` from `backend/.env` via `python-dotenv`, verified the authenticated API rate limit (`5,000` requests/hour), preserved every existing JSONL record byte-for-byte, deduplicated overlapping items by `github_id` and issue/PR number, and paginated through the entire remaining history of `fastapi/fastapi` down to PR `#1` (`2018-12-09`) and Issue `#2` (`2019-01-05`).

- **Acquisition completion status:** **COMPLETE** (zero remaining pages, zero warnings).
- **Previous records preserved?** Yes — verified byte-for-byte (`prefix_issues_match=True`, `prefix_prs_match=True`).
- **Commit dataset & Git extraction manifest preserved?** Yes — `backend/data/raw/fastapi/commits.jsonl` SHA-256 (`93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`) verified unchanged.
- **SZZ labeling or ML training performed?** No.
- **Frontend modified?** No.
- **Credentials exposed?** No token value appears in CLI output, JSONL artifacts, manifests, or this report.

---

## 2. Implemented / Updated Components

| Component | Path | Responsibility |
| --- | --- | --- |
| Bug-Candidate Rules | `backend/app/services/bug_candidate.py` | Transparent provisional classification (`classify_bug_candidate()`, `is_bug_label_present()`), preserving original labels, recording `bug_candidate_status`, `bug_candidate_reason`, and `matched_signals`, excluding non-bug/invalidating labels, and never assuming `closed == bug`. |
| GitHub REST Client | `backend/app/services/github_service.py` | Extended `GitHubService` with `fetch_rate_limit()`, `github_id` tracking on `GitHubIssueRecord` / `GitHubPullRequestRecord`, unified `_paginate_collection()` supporting `start_page`, unlimited `max_pages=0`, stable ID + number deduplication, head catch-up stopping (`stop_at_known_number`), gapless tail overlap verification (`ensure_overlap_min_number`), HTTP `301` redirects, exponential backoff retries, and rate-limit detection. |
| Incremental Orchestrator | `backend/app/services/github_acquisition.py` | Reads existing `issues.jsonl`, `pull_requests.jsonl`, and manifest; probes `/rate_limit`; runs head catch-up (`page=1`) + tail continuation (`resumed_from_issue_page=15`, `resumed_from_pr_page=12`); appends only newly discovered deduplicated records (`mode="a"`); and writes complete manifest statistics and SHA-256 checksums. |
| Acquisition CLI | `backend/scripts/acquire_github_data.py` | Explicitly calls `load_dotenv(BACKEND_ROOT / ".env", override=True)` before loading `GITHUB_TOKEN`, adds `--check-auth` and `--fresh` flags, and defaults `--max-issue-pages 0` / `--max-pr-pages 0` for complete pagination. |
| Requirements | `backend/requirements.txt` | Added explicit `python-dotenv>=1.0.0,<2.0.0` dependency. |
| Automated Tests | `backend/tests/test_github_acquisition.py` | Mocked `httpx.MockTransport` tests covering bug-candidate rules, pagination, missing fields, transient retries, rate limits, HTTP `301` redirect following, `/rate_limit` verification, byte-for-byte prefix preservation, and multi-run incremental resumption without re-fetching completed pages. |

---

## 3. Authenticated Acquisition Execution (`fastapi/fastapi`)

1. **Authentication & rate-limit verification (`--check-auth`):**
   - `token_configured: true`, `authenticated_tier: true`
   - Rate limit before run: `limit: 5000`, `remaining: 5000`, `used: 0`
2. **Full incremental acquisition command (from `backend/`):**
   ```powershell
   .\.venv\Scripts\python.exe scripts/acquire_github_data.py --owner fastapi --repo fastapi --per-page 100 --max-issue-pages 0 --max-pr-pages 0
   ```
3. **Execution telemetry recorded in manifest (`2026-12-07T13:23:50.699618+00:00`):**
   - `retrieval_status`: `"complete"` (`pagination_complete: true`, `warnings: []`)
   - API calls consumed across head catch-up, tail pagination, metadata & rate probes: `151` (`remaining: 4849` after completion).
   - `resumed_from_issue_page`: `15` (`pages_fetched_this_run: 91`, cumulative `pages_fetched: 103`, `duplicate_items_skipped: 13`, `skipped_items: 5,531` PR summaries from `/issues`).
   - `resumed_from_pr_page`: `12` (`pages_fetched_this_run: 59`, cumulative `pages_fetched: 68`, `duplicate_items_skipped: 300`).

### Complete Dataset & Integrity Verification

| Artifact / Check | Result | Details |
| --- | --- | --- |
| `backend/data/raw/fastapi/issues.jsonl` | `3,565` unique records | `66` preserved + `3,499` newly appended (`issue_number` range `2..16871`; `created_at` `2019-01-05T05:07:49Z .. 2026-12-04T18:43:36Z`) |
| `issues.jsonl` duplicate check | Passed (`0` duplicates) | `3,565` unique `issue_number`s; `3,499` non-null `github_id`s all unique |
| `issues.jsonl` prior-record preservation | Verified exact | First `222,143` bytes SHA-256 matches prior snapshot (`d5f29c10c2c45ec42cfe5ab411a0d6868dfbd7de3b57c26d2e9ab2b364ef0b30`) |
| `issues.jsonl` full SHA-256 & size | Verified against manifest | `9ddd216ca40056e3dcb9d2ab031bb8dfc7ed5be4279f021e1e709dc774993809` (`10,890,801` bytes) |
| Issues provisional signals | `128` bug candidates | `121` explicit bug-labeled; `146` with issue/PR cross-references |
| `backend/data/raw/fastapi/pull_requests.jsonl` | `6,708` unique records | `1,200` preserved + `5,508` newly appended (`pr_number` range `1..16887`; `created_at` `2018-12-09T16:25:56Z .. 2026-12-07T03:17:43Z`) |
| `pull_requests.jsonl` duplicate check | Passed (`0` duplicates) | `6,708` unique `pr_number`s; `5,508` non-null `github_id`s all unique |
| `pull_requests.jsonl` prior-record preservation | Verified exact | First `3,933,560` bytes SHA-256 matches prior snapshot (`ce5a3366339d1149dfbdc90cf9eb6d037e19b3dd723434fb8d7d6ad13be11964`) |
| `pull_requests.jsonl` full SHA-256 & size | Verified against manifest | `0317b5ea3c5b37bb490e4a2fb6945317341d29f67f0ce8eedc58ff0e4478ceaf` (`12,562,761` bytes) |
| PR merge & provisional signals | `3,848` merged PRs | `178` provisional bug candidates; `1,100` with cross-references; `257` with explicit fixing references (`Fixes/Closes/Resolves #N`) |
| `backend/data/raw/fastapi/commits.jsonl` | Unchanged | SHA-256 verified as `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3` |
| Provenance manifest | Verified | `backend/data/manifests/fastapi_github_acquisition_manifest.json` |

---

## 4. Backend Test Verification

- **Command executed (from `backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Result:** `19 passed, 3 warnings in 8.84s` (`0` failures, `0` skipped tests).
- All 19 backend tests pass (including `test_rate_limit_check_and_incremental_resume_preserves_existing_records` and all existing Phase 8.2 / API / SZZ / validator tests); the 3 warnings are pre-existing Starlette `TestClient` and Pydantic `Field(example=...)` deprecation notices.
