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
