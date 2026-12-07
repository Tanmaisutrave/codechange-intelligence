# Phase 8.3 — GitHub Issue & Bug-Fix Data Acquisition Report

## 1. Summary

Phase 8.3 implemented a real GitHub REST API v3 issue and pull-request acquisition pipeline for `tiangolo/fastapi` (which permanently redirects on GitHub REST API via HTTP `301` to canonical repository `fastapi/fastapi`), verified with mocked `pytest` coverage and a real acquisition run stored under `backend/data/raw/fastapi/` and `backend/data/manifests/`.

- **SZZ labeling executed?** No. As specified, Phase 8.3 stopped at issue/PR acquisition and provisional bug-candidate metadata identification.
- **Existing commit data modified?** No. `backend/data/raw/fastapi/commits.jsonl` remains untouched (SHA-256 `93cf1b9f39dd02298c2bcfce6b22c21b6e6c77e6c832f93c1a682ce0756c96e3`).
- **Frontend modified?** No.

---

## 2. Implemented Components

| Component | Path | Responsibility |
| --- | --- | --- |
| Bug-Candidate Rules | `backend/app/services/bug_candidate.py` | Transparent provisional classification via `classify_bug_candidate()` and `is_bug_label_present()`, preserving original labels and recording explicit `bug_candidate_status`, `bug_candidate_reason`, and `matched_signals`. Excludes `enhancement`, `feature`, `documentation`, `chore`, `maintenance`, and invalidating labels (`not a bug`, `invalid`, `duplicate`, `wontfix`), and never assumes `closed == bug`. |
| GitHub REST Client | `backend/app/services/github_service.py` | Extended `GitHubService` with `follow_redirects=True` (resolving HTTP `301` repository renames), retry backoff on `TimeoutException` / `NetworkError` / HTTP `500, 502, 503, 504`, primary/secondary rate-limit detection (`GitHubRateLimitError`), deduplication across pages, missing optional field tolerance, `GitHubPullRequestRecord`, `PaginatedFetchResult`, `fetch_issues_paginated()`, and `fetch_pull_requests_paginated()`. |
| Acquisition Orchestrator | `backend/app/services/github_acquisition.py` | Coordinates metadata, pure issues (excluding PR summaries returned on `/issues`), and pull requests (`merged_at`, `merge_commit_sha`, `head_ref`, `base_ref`, issue cross-references), writes `issues.jsonl` and `pull_requests.jsonl`, and writes a SHA-256 provenance manifest via `ml.datasets.provenance.write_provenance_manifest`. |
| Acquisition CLI | `backend/scripts/acquire_github_data.py` | CLI accepting `--owner`, `--repo`, `--output-dir`, `--manifest-path`, `--state`, `--per-page`, `--max-issue-pages`, `--max-pr-pages`, `--max-retries`, and `--timeout-seconds`, optionally loading `GITHUB_TOKEN` from `Settings` without logging or persisting secrets. |
| Automated Tests | `backend/tests/test_github_acquisition.py` | Mocked `httpx.MockTransport` tests covering bug-candidate classification rules, pagination, cross-page deduplication, missing optional fields, PR parsing, transient error retries, rate-limit handling, partial retrieval status tracking, manifest SHA-256 checksums, and HTTP `301` redirect following. |

---

## 3. Real Acquisition Execution (`tiangolo/fastapi`)

- **Command executed (from `backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/acquire_github_data.py --owner tiangolo --repo fastapi --per-page 100 --max-issue-pages 15 --max-pr-pages 12
  ```
- **Authentication state:** `authenticated: false` (`GITHUB_TOKEN` not configured; public unauthenticated rate limit applies).
- **Canonical repository resolved via HTTP 301 redirect:** `fastapi/fastapi` (default branch `master`, license `MIT`, `has_issues: true`).
- **Retrieval status:** `partial_max_pages` (`pagination_complete: false`) — deliberately bounded to `--max-issue-pages 15` and `--max-pr-pages 12` to stay within GitHub's 60 requests/hour unauthenticated quota (`rate_limit.remaining: 25` after completion).
- **Manifest warnings recorded:**
  - `Issues pagination stopped at configured max_pages=15; more pages remain.`
  - `Pull requests pagination stopped at configured max_pages=12; more pages remain.`

### Dataset Counts & Provisional Signal Summary

| Artifact / Metric | Value | Notes |
| --- | ---: | --- |
| `issues.jsonl` path | `backend/data/raw/fastapi/issues.jsonl` | Pure issues only (`222,143` bytes) |
| `issues.jsonl` SHA-256 | `d5f29c10c2c45ec42cfe5ab411a0d6868dfbd7de3b57c26d2e9ab2b364ef0b30` | Verified against manifest |
| Raw `/issues` items fetched | `1,500` | Across `15` pages |
| PR summaries skipped from `/issues` | `1,434` | Excluded from `issues.jsonl` to prevent duplication |
| Unique issue records stored | `66` | `0` duplicate numbers skipped |
| Issues with provisional bug-candidate status | `7` (`4` explicit bug-labeled) | Includes e.g. `#16803` (`regression`), `#16417` (`bug`), `#16138` (`bug:`), `#16010` (`bug`), `#15764` (`bug`) |
| Issues referencing other issues/PRs | `14` | Extracted deterministically |
| `pull_requests.jsonl` path | `backend/data/raw/fastapi/pull_requests.jsonl` | From `/pulls` endpoint (`3,933,560` bytes) |
| `pull_requests.jsonl` SHA-256 | `ce5a3366339d1149dfbdc90cf9eb6d037e19b3dd723434fb8d7d6ad13be11964` | Verified against manifest |
| Unique PR records stored | `1,200` | Across `12` pages (`0` duplicates) |
| Merged PRs in sample | `623` | Include `merged_at` and `merge_commit_sha` |
| PRs with provisional bug-candidate status | `42` | E.g. `#16881`, `#16861`, `#16739`, `#16734`, `#16730` |
| PRs with generic issue references | `171` | Extracted from title and body |
| PRs with explicit fixing references (`Fixes/Closes/Resolves #N`) | `79` | Ready for future SZZ linking |
| Provenance manifest | `backend/data/manifests/fastapi_github_acquisition_manifest.json` | Generated UTC `2026-12-06T11:44:40.895909+00:00` |

> [!NOTE]
> One formatting detail observed during JSONL validation: real GitHub issue bodies can contain Unicode line/paragraph separators (`\u2028` / `\u2029`), which cause Python's `str.splitlines()` to split mid-JSON-line. Reading JSONL line-by-line via file iteration (`for line in file_handle`) parses all `66` issue records and `1,200` PR records cleanly without errors.

---

## 4. Test Verification

- **Command executed (from `backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Result:** `18 passed, 3 warnings in 7.15s` (`0` failures, `0` skipped tests).
- Includes all 13 pre-existing Phase 8.2 tests plus 5 new Phase 8.3 mocked tests in `tests/test_github_acquisition.py`.
