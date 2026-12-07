import hashlib
import json
from pathlib import Path

import httpx
import pytest

from app.services.bug_candidate import classify_bug_candidate
from app.services.github_acquisition import acquire_github_repository_data
from app.services.github_service import GitHubAPIError, GitHubRateLimitError, GitHubService


def test_bug_candidate_classification_rules() -> None:
    # Explicit bug/regression labels
    for label in ("bug", "type: bug", "kind/bug", "regression"):
        res = classify_bug_candidate([label, "triage"], title="Parser crash", state="closed")
        assert res.is_bug_candidate is True
        assert res.bug_candidate_status == "provisional_bug_candidate"
        assert res.original_labels == [label, "triage"]

    # Exclusion labels prevent feature/docs/maintenance from becoming bug candidates
    for non_bug in ("enhancement", "feature", "documentation", "chore", "maintenance"):
        res = classify_bug_candidate(
            [non_bug],
            title="Regression fix in wording",
            state="closed",
        )
        assert res.is_bug_candidate is False
        assert res.bug_candidate_status == "excluded_non_bug"

    # Invalidating labels reject even if bug label was attached
    res_invalid = classify_bug_candidate(["bug", "not a bug"], title="[BUG] User typo", state="closed")
    assert res_invalid.is_bug_candidate is False
    assert res_invalid.bug_candidate_status == "excluded_invalidated"

    # Closed state alone must NEVER be treated as a bug
    res_closed_plain = classify_bug_candidate([], title="Bump ruff version", state="closed")
    assert res_closed_plain.is_bug_candidate is False
    assert res_closed_plain.bug_candidate_status == "not_bug_candidate"
    assert "closed_not_assumed_bug" in res_closed_plain.bug_candidate_reason

    # Explicit title bug/regression cue without exclusion labels
    res_title = classify_bug_candidate([], title="[BUG] Fails on empty body", state="open")
    assert res_title.is_bug_candidate is True
    assert res_title.bug_candidate_status == "provisional_bug_candidate"


def test_acquisition_pagination_dedup_missing_fields_and_manifest(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        page = request.url.params.get("page", "1")

        if path == "/repos/org/demo":
            return httpx.Response(
                200,
                headers={"X-RateLimit-Remaining": "4999", "X-RateLimit-Reset": "1800000000"},
                json={
                    "full_name": "org/demo",
                    "default_branch": "main",
                    "license": {"spdx_id": "MIT", "name": "MIT License"},
                    "has_issues": True,
                    "open_issues_count": 5,
                    "created_at": "2020-01-01T00:00:00Z",
                    "pushed_at": "2026-01-01T00:00:00Z",
                    "language": "Python",
                    "stargazers_count": 100,
                    "archived": False,
                },
            )

        if path == "/repos/org/demo/issues":
            if page == "2":
                return httpx.Response(
                    200,
                    headers={"X-RateLimit-Remaining": "4997"},
                    json=[
                        # Duplicate issue #10 across page boundary -> deduplicated
                        {
                            "number": 10,
                            "title": "Crash on null payload",
                            "body": "Fixes #9",
                            "state": "closed",
                            "labels": [{"name": "type: bug"}],
                            "created_at": "2025-01-02T00:00:00Z",
                            "updated_at": "2025-01-03T00:00:00Z",
                            "closed_at": "2025-01-03T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/10",
                        },
                        # Issue with missing optional fields (body=None, milestone=None, closed_at=None)
                        {
                            "number": 11,
                            "title": "Add dark mode docs",
                            "body": None,
                            "state": "open",
                            "labels": [{"name": "documentation"}],
                            "milestone": None,
                            "created_at": "2025-01-04T00:00:00Z",
                            "updated_at": None,
                            "closed_at": None,
                            "html_url": "https://github.com/org/demo/issues/11",
                        },
                    ],
                )
            return httpx.Response(
                200,
                headers={
                    "Link": '<https://api.github.com/repos/org/demo/issues?page=2>; rel="next"',
                    "X-RateLimit-Remaining": "4998",
                },
                json=[
                    {
                        "number": 10,
                        "title": "Crash on null payload",
                        "body": "Fixes #9",
                        "state": "closed",
                        "labels": [{"name": "type: bug"}],
                        "milestone": {"title": "v1.0.1"},
                        "created_at": "2025-01-02T00:00:00Z",
                        "updated_at": "2025-01-03T00:00:00Z",
                        "closed_at": "2025-01-03T00:00:00Z",
                        "html_url": "https://github.com/org/demo/issues/10",
                    },
                    # PR summary returned by /issues -> excluded from issues.jsonl
                    {
                        "number": 12,
                        "title": "PR appearing in /issues",
                        "state": "closed",
                        "labels": [],
                        "pull_request": {"url": "https://api.github.com/repos/org/demo/pulls/12"},
                        "created_at": "2025-01-05T00:00:00Z",
                        "html_url": "https://github.com/org/demo/pull/12",
                    },
                ],
            )

        if path == "/repos/org/demo/pulls":
            return httpx.Response(
                200,
                headers={"X-RateLimit-Remaining": "4996"},
                json=[
                    {
                        "number": 12,
                        "title": "Fix null payload crash",
                        "body": "Closes #10",
                        "state": "closed",
                        "labels": [{"name": "bug"}],
                        "milestone": {"title": "v1.0.1"},
                        "created_at": "2025-01-05T00:00:00Z",
                        "updated_at": "2025-01-06T00:00:00Z",
                        "closed_at": "2025-01-06T00:00:00Z",
                        "merged_at": "2025-01-06T00:00:00Z",
                        "merge_commit_sha": "abcdef1234567890abcdef1234567890abcdef12",
                        "html_url": "https://github.com/org/demo/pull/12",
                        "head": {"ref": "fix/null-payload"},
                        "base": {"ref": "main"},
                    }
                ],
            )

        return httpx.Response(404, json={"message": "Not Found"})

    out_dir = tmp_path / "raw" / "demo"
    manifest_path = tmp_path / "manifests" / "demo_manifest.json"
    transport = httpx.MockTransport(handler)

    with GitHubService(token="fake-token", transport=transport, sleep_fn=lambda _s: None) as svc:
        summary = acquire_github_repository_data(
            owner="org",
            repo="demo",
            output_dir=out_dir,
            manifest_path=manifest_path,
            service=svc,
            authenticated=True,
            max_issue_pages=5,
            max_pr_pages=5,
        )

    assert summary.retrieval_status == "complete"
    assert summary.pagination_complete is True
    assert summary.issues_count == 2
    assert summary.pull_requests_count == 1
    assert summary.provisional_bug_issue_count == 1
    assert summary.provisional_bug_pr_count == 1

    issues_lines = (out_dir / "issues.jsonl").read_text(encoding="utf-8").strip().splitlines()
    prs_lines = (out_dir / "pull_requests.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(issues_lines) == 2
    assert len(prs_lines) == 1

    issue_0 = json.loads(issues_lines[0])
    issue_1 = json.loads(issues_lines[1])
    pr_0 = json.loads(prs_lines[0])

    assert issue_0["issue_number"] == 10
    assert issue_0["milestone"] == "v1.0.1"
    assert issue_0["is_bug_candidate"] is True
    assert issue_1["issue_number"] == 11
    assert issue_1["body"] == ""
    assert issue_1["milestone"] is None
    assert issue_1["is_bug_candidate"] is False

    assert pr_0["pr_number"] == 12
    assert pr_0["merged_at"] == "2025-01-06T00:00:00Z"
    assert pr_0["merge_commit_sha"] == "abcdef1234567890abcdef1234567890abcdef12"
    assert pr_0["fixing_issue_references"] == [10]
    assert pr_0["head_ref"] == "fix/null-payload"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["repository"] == "org/demo"
    assert manifest["parameters"]["pagination_complete"] is True
    assert manifest["parameters"]["issues"]["duplicate_items_skipped"] == 1
    assert manifest["parameters"]["issues"]["skipped_items"] == 1
    assert "fake-token" not in manifest_path.read_text(encoding="utf-8")

    # Verify SHA-256 checksum matches actual file on disk
    issues_sha = hashlib.sha256((out_dir / "issues.jsonl").read_bytes()).hexdigest()
    assert any(a["sha256"] == issues_sha for a in manifest["artifacts"])


def test_retries_on_transient_errors_and_fails_cleanly() -> None:
    attempts = {"count": 0}

    def flaky_handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise httpx.TimeoutException("simulated timeout")
        if attempts["count"] == 2:
            return httpx.Response(503, json={"message": "Service Unavailable"})
        return httpx.Response(200, json={"full_name": "org/demo", "has_issues": True})

    with GitHubService(
        max_retries=2,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(flaky_handler),
    ) as svc:
        meta = svc.fetch_repository_metadata("org", "demo")

    assert attempts["count"] == 3
    assert meta["full_name"] == "org/demo"

    def always_timeout(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down")

    with GitHubService(
        max_retries=1,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(always_timeout),
    ) as svc_fail:
        with pytest.raises(GitHubAPIError, match="after 2 attempts"):
            svc_fail.fetch_repository_metadata("org", "demo")


def test_partial_retrieval_on_rate_limit_and_max_pages(tmp_path: Path) -> None:
    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        page = request.url.params.get("page", "1")
        if path == "/repos/org/demo":
            return httpx.Response(200, json={"full_name": "org/demo", "has_issues": True})
        if path == "/repos/org/demo/issues":
            if page == "1":
                return httpx.Response(
                    200,
                    headers={
                        "Link": '<https://api.github.com/repos/org/demo/issues?page=2>; rel="next"',
                        "X-RateLimit-Remaining": "1",
                    },
                    json=[
                        {
                            "number": 1,
                            "title": "Bug 1",
                            "state": "closed",
                            "labels": [{"name": "bug"}],
                            "created_at": "2025-01-01T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/1",
                        }
                    ],
                )
            return httpx.Response(
                403,
                headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1800000000"},
                json={"message": "API rate limit exceeded"},
            )
        if path == "/repos/org/demo/pulls":
            return httpx.Response(
                429,
                headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1800000000"},
                json={"message": "API rate limit exceeded"},
            )
        return httpx.Response(404)

    out_dir = tmp_path / "raw" / "demo"
    manifest_path = tmp_path / "manifests" / "demo_rl.json"

    with GitHubService(transport=httpx.MockTransport(rate_limit_handler), max_retries=0) as svc:
        summary = acquire_github_repository_data(
            owner="org",
            repo="demo",
            output_dir=out_dir,
            manifest_path=manifest_path,
            service=svc,
            max_issue_pages=5,
            max_pr_pages=5,
        )

    assert summary.retrieval_status == "partial_rate_limited"
    assert summary.pagination_complete is False
    assert summary.issues_count == 1
    assert summary.pull_requests_count == 0
    assert len(summary.warnings) >= 2

    # Strict direct call raises GitHubRateLimitError
    with GitHubService(transport=httpx.MockTransport(rate_limit_handler), max_retries=0) as svc:
        with pytest.raises(GitHubRateLimitError):
            svc.fetch_issues("org", "demo", max_pages=5)


def test_follows_301_repository_redirect() -> None:
    def redirect_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repos/old-org/moved-repo":
            return httpx.Response(
                301,
                headers={"Location": "https://api.github.com/repos/new-org/moved-repo"},
                json={"message": "Moved Permanently"},
            )
        if request.url.path == "/repos/new-org/moved-repo":
            return httpx.Response(
                200,
                json={"full_name": "new-org/moved-repo", "has_issues": True},
            )
        return httpx.Response(404)

    with GitHubService(transport=httpx.MockTransport(redirect_handler)) as svc:
        meta = svc.fetch_repository_metadata("old-org", "moved-repo")

    assert meta["full_name"] == "new-org/moved-repo"
    assert meta["has_issues"] is True


def test_rate_limit_check_and_incremental_resume_preserves_existing_records(tmp_path: Path) -> None:
    calls: list[tuple[str, str]] = []
    include_new_head_item = {"enabled": False}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        page = request.url.params.get("page", "1")
        calls.append((path, page))

        if path == "/rate_limit":
            return httpx.Response(
                200,
                json={
                    "resources": {
                        "core": {"limit": 5000, "used": 10, "remaining": 4990, "reset": 1800000000}
                    }
                },
            )
        if path == "/repos/org/demo":
            return httpx.Response(200, json={"full_name": "org/demo", "has_issues": True})

        if path == "/repos/org/demo/issues":
            if page == "1":
                items = [
                    {
                        "id": 9001,
                        "number": 20,
                        "title": "Existing issue 20",
                        "state": "open",
                        "labels": [{"name": "bug"}],
                        "created_at": "2026-01-02T00:00:00Z",
                        "html_url": "https://github.com/org/demo/issues/20",
                    }
                ]
                if include_new_head_item["enabled"]:
                    items.insert(
                        0,
                        {
                            "id": 9009,
                            "number": 21,
                            "title": "Brand new issue 21",
                            "state": "open",
                            "labels": [{"name": "bug"}],
                            "created_at": "2026-01-03T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/21",
                        },
                    )
                return httpx.Response(
                    200,
                    headers={"Link": '<https://api.github.com/repos/org/demo/issues?page=2>; rel="next"'},
                    json=items,
                )
            if page == "2":
                return httpx.Response(
                    200,
                    headers={"Link": '<https://api.github.com/repos/org/demo/issues?page=3>; rel="next"'},
                    json=[
                        # Overlap duplicate #20 (by github_id & number) + older #15
                        {
                            "id": 9001,
                            "number": 20,
                            "title": "Existing issue 20",
                            "state": "open",
                            "labels": [{"name": "bug"}],
                            "created_at": "2026-01-02T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/20",
                        },
                        {
                            "id": 8900,
                            "number": 15,
                            "title": "Middle issue 15",
                            "state": "closed",
                            "labels": [],
                            "created_at": "2025-12-01T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/15",
                        },
                    ],
                )
            if page == "3":
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": 8800,
                            "number": 10,
                            "title": "Oldest issue 10",
                            "state": "closed",
                            "labels": [{"name": "bug"}],
                            "created_at": "2025-11-01T00:00:00Z",
                            "html_url": "https://github.com/org/demo/issues/10",
                        }
                    ],
                )

        if path == "/repos/org/demo/pulls":
            if page == "1":
                return httpx.Response(
                    200,
                    headers={"Link": '<https://api.github.com/repos/org/demo/pulls?page=2>; rel="next"'},
                    json=[
                        {
                            "id": 7002,
                            "number": 19,
                            "title": "PR 19",
                            "state": "closed",
                            "labels": [],
                            "created_at": "2026-01-01T00:00:00Z",
                            "merged_at": "2026-01-01T12:00:00Z",
                            "merge_commit_sha": "a" * 40,
                            "html_url": "https://github.com/org/demo/pull/19",
                        }
                    ],
                )
            if page == "2":
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": 7001,
                            "number": 14,
                            "title": "PR 14",
                            "body": "Fixes #15",
                            "state": "closed",
                            "labels": [{"name": "bug"}],
                            "created_at": "2025-12-02T00:00:00Z",
                            "merged_at": "2025-12-02T12:00:00Z",
                            "merge_commit_sha": "b" * 40,
                            "html_url": "https://github.com/org/demo/pull/14",
                        }
                    ],
                )
        return httpx.Response(404)

    out_dir = tmp_path / "raw" / "demo"
    manifest_path = tmp_path / "manifests" / "demo_resume.json"

    # Run 1: partial 1 page each
    with GitHubService(token="pat-secret", transport=httpx.MockTransport(handler)) as svc:
        r1 = acquire_github_repository_data(
            owner="org",
            repo="demo",
            output_dir=out_dir,
            manifest_path=manifest_path,
            service=svc,
            authenticated=True,
            max_issue_pages=1,
            max_pr_pages=1,
        )

    assert r1.retrieval_status == "partial_max_pages"
    assert r1.issues_count == 1
    assert r1.pull_requests_count == 1

    # Capture original raw bytes on disk to prove existing lines are preserved untouched
    issues_prefix = (out_dir / "issues.jsonl").read_bytes()
    prs_prefix = (out_dir / "pull_requests.jsonl").read_bytes()

    # Run 2: resume unlimited (max_pages=0), with new head item #21 + tail pages
    include_new_head_item["enabled"] = True
    calls.clear()
    with GitHubService(token="pat-secret", transport=httpx.MockTransport(handler)) as svc:
        r2 = acquire_github_repository_data(
            owner="org",
            repo="demo",
            output_dir=out_dir,
            manifest_path=manifest_path,
            service=svc,
            authenticated=True,
            max_issue_pages=0,
            max_pr_pages=0,
        )

    assert r2.retrieval_status == "complete"
    assert r2.pagination_complete is True
    assert r2.authenticated is True
    assert r2.preserved_issues_count == 1
    assert r2.newly_appended_issues == 3  # #21, #15, #10 (#20 deduplicated)
    assert r2.issues_count == 4
    assert r2.preserved_pull_requests_count == 1
    assert r2.newly_appended_pull_requests == 1  # #14
    assert r2.pull_requests_count == 2

    # Existing bytes must remain byte-for-byte intact at start of files
    assert (out_dir / "issues.jsonl").read_bytes().startswith(issues_prefix)
    assert (out_dir / "pull_requests.jsonl").read_bytes().startswith(prs_prefix)

    # Run 3: already complete -> tail must NOT be re-fetched!
    calls.clear()
    with GitHubService(token="pat-secret", transport=httpx.MockTransport(handler)) as svc:
        r3 = acquire_github_repository_data(
            owner="org",
            repo="demo",
            output_dir=out_dir,
            manifest_path=manifest_path,
            service=svc,
            authenticated=True,
            max_issue_pages=0,
            max_pr_pages=0,
        )

    assert r3.newly_appended_issues == 0
    assert r3.newly_appended_pull_requests == 0
    assert r3.pagination_complete is True
    # Only page 1 head check was hit for issues and pulls
    assert ("/repos/org/demo/issues", "3") not in calls
    assert ("/repos/org/demo/pulls", "2") not in calls
    assert "pat-secret" not in manifest_path.read_text(encoding="utf-8")
