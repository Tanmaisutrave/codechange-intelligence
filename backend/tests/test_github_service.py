import httpx
import pytest
from app.services.github_service import (
    GitHubRateLimitError,
    GitHubService,
    extract_fixing_issue_references,
    extract_issue_references,
    is_bug_label_present,
)


def test_bug_label_and_reference_parsing() -> None:
    assert is_bug_label_present(["triage", "Bug"]) is True
    assert is_bug_label_present(["type: bug"]) is True
    assert is_bug_label_present(["enhancement", "docs"]) is False

    assert extract_fixing_issue_references("fix: token check (Fixes #142, resolves #98)") == [142, 98]
    assert extract_issue_references("See #15 and Closes #22") == [22, 15]


def test_github_issue_pagination_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.params.get("page", "1")
        if str(request.url).endswith("page=2") or page == "2":
            return httpx.Response(
                200,
                json=[
                    {
                        "number": 102,
                        "title": "Docs typo",
                        "body": "",
                        "state": "closed",
                        "labels": [{"name": "documentation"}],
                        "created_at": "2025-05-02T00:00:00Z",
                        "closed_at": "2025-05-03T00:00:00Z",
                        "html_url": "https://github.com/org/repo/issues/102",
                    }
                ],
            )
        return httpx.Response(
            200,
            headers={
                "Link": '<https://api.github.com/repos/org/repo/issues?page=2>; rel="next"'
            },
            json=[
                {
                    "number": 101,
                    "title": "Null pointer in retry path",
                    "body": "Related to #99",
                    "state": "closed",
                    "labels": [{"name": "bug"}],
                    "created_at": "2025-05-01T00:00:00Z",
                    "closed_at": "2025-05-02T00:00:00Z",
                    "html_url": "https://github.com/org/repo/issues/101",
                }
            ],
        )

    transport = httpx.MockTransport(handler)
    with GitHubService(token="test-token", transport=transport) as gh:
        issues = gh.fetch_issues("org", "repo", max_pages=5)

    assert len(issues) == 2
    assert issues[0].issue_number == 101
    assert issues[0].is_bug_labeled is True
    assert issues[0].referenced_issues == [99]
    assert issues[1].issue_number == 102
    assert issues[1].is_bug_labeled is False


def test_github_rate_limit_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1790000000"},
            json={"message": "API rate limit exceeded"},
        )

    transport = httpx.MockTransport(handler)
    with GitHubService(transport=transport) as gh:
        with pytest.raises(GitHubRateLimitError):
            gh.fetch_repository_metadata("org", "repo")
