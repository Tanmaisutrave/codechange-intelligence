"""Orchestration layer for Phase 8.3 GitHub issue & PR acquisition."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from app.services.github_service import (
    GitHubAPIError,
    GitHubRateLimitError,
    GitHubService,
    PaginatedFetchResult,
)
from ml.datasets.provenance import write_provenance_manifest

ACQUISITION_SCRIPT_VERSION = "0.2.0"


@dataclass(slots=True)
class GitHubAcquisitionSummary:
    repository: str
    retrieval_status: str
    pagination_complete: bool
    issues_count: int
    pull_requests_count: int
    issues_pages_fetched: int
    pull_requests_pages_fetched: int
    provisional_bug_issue_count: int
    provisional_bug_pr_count: int
    issues_path: str
    pull_requests_path: str
    manifest_path: str
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _write_jsonl(path: Path, records: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            payload = record.to_dict() if hasattr(record, "to_dict") else dict(record)
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _combine_status(
    issue_res: PaginatedFetchResult,
    pr_res: PaginatedFetchResult,
    metadata_warning: str | None,
) -> tuple[str, bool]:
    complete = issue_res.pagination_complete and pr_res.pagination_complete and (
        metadata_warning is None
    )
    if complete:
        return "complete", True

    statuses = {issue_res.status, pr_res.status}
    if "partial_rate_limited" in statuses:
        return "partial_rate_limited", False
    if "partial_error" in statuses or "partial_unexpected_payload" in statuses:
        return "partial_error", False
    if "partial_max_pages" in statuses:
        return "partial_max_pages", False
    return "partial", False


def acquire_github_repository_data(
    *,
    owner: str,
    repo: str,
    output_dir: Path,
    manifest_path: Path,
    service: GitHubService,
    authenticated: bool = False,
    state: str = "all",
    per_page: int = 100,
    max_issue_pages: int = 10,
    max_pr_pages: int = 10,
) -> GitHubAcquisitionSummary:
    """Fetch issues, PRs, and metadata, write JSONL outputs, and emit provenance manifest."""
    full_name = f"{owner}/{repo}"
    output_dir.mkdir(parents=True, exist_ok=True)

    repo_metadata: dict[str, Any] | None = None
    metadata_warning: str | None = None
    try:
        repo_metadata = service.fetch_repository_metadata(owner, repo)
    except (GitHubRateLimitError, GitHubAPIError) as exc:
        metadata_warning = f"Repository metadata request failed: {exc}"

    issue_result = service.fetch_issues_paginated(
        owner,
        repo,
        state=state,
        per_page=per_page,
        max_pages=max_issue_pages,
        exclude_pull_requests=True,
        allow_partial=True,
    )
    pr_result = service.fetch_pull_requests_paginated(
        owner,
        repo,
        state=state,
        per_page=per_page,
        max_pages=max_pr_pages,
        allow_partial=True,
    )

    issues_path = output_dir / "issues.jsonl"
    prs_path = output_dir / "pull_requests.jsonl"
    _write_jsonl(issues_path, issue_result.records)
    _write_jsonl(prs_path, pr_result.records)

    warnings: list[str] = []
    if metadata_warning:
        warnings.append(metadata_warning)
    warnings.extend(issue_result.warnings)
    warnings.extend(pr_result.warnings)

    overall_status, pagination_complete = _combine_status(
        issue_result, pr_result, metadata_warning
    )

    issue_bug_candidates = sum(1 for r in issue_result.records if r.is_bug_candidate)
    issue_bug_labeled = sum(1 for r in issue_result.records if r.is_bug_labeled)
    issue_refs = sum(1 for r in issue_result.records if r.referenced_issues)

    pr_bug_candidates = sum(1 for r in pr_result.records if r.is_bug_candidate)
    pr_merged = sum(1 for r in pr_result.records if r.merged_at)
    pr_refs = sum(1 for r in pr_result.records if r.referenced_issues)
    pr_fixing_refs = sum(1 for r in pr_result.records if r.fixing_issue_references)

    notes = [
        "Issues and pull requests are stored in separate JSONL files; PR items returned by /issues are excluded from issues.jsonl to avoid duplication.",
        "Bug-candidate flags are provisional signals from explicit labels/title cues only; SZZ bug-introducing commit labeling has NOT been performed.",
    ]
    if not pagination_complete:
        notes.append(
            f"INCOMPLETE RETRIEVAL ({overall_status}): full GitHub history was NOT exhausted. Inspect warnings and page counts before downstream SZZ analysis."
        )

    write_provenance_manifest(
        manifest_path,
        stage="github_issue_and_pr_acquisition",
        source_url=f"https://api.github.com/repos/{full_name}",
        repository=full_name,
        parameters={
            "script_version": ACQUISITION_SCRIPT_VERSION,
            "state": state,
            "per_page": per_page,
            "max_issue_pages": max_issue_pages,
            "max_pr_pages": max_pr_pages,
            "max_retries": service.max_retries,
            "authenticated": authenticated,
            "retrieval_status": overall_status,
            "pagination_complete": pagination_complete,
            "repository_metadata": repo_metadata,
            "issues": {
                "pages_fetched": issue_result.pages_fetched,
                "pagination_complete": issue_result.pagination_complete,
                "status": issue_result.status,
                "record_count": len(issue_result.records),
                "raw_items_seen": issue_result.raw_items_seen,
                "skipped_items": issue_result.skipped_items,
                "duplicate_items_skipped": issue_result.duplicate_items_skipped,
                "provisional_bug_candidates": issue_bug_candidates,
                "explicit_bug_labeled": issue_bug_labeled,
                "issues_with_cross_references": issue_refs,
            },
            "pull_requests": {
                "pages_fetched": pr_result.pages_fetched,
                "pagination_complete": pr_result.pagination_complete,
                "status": pr_result.status,
                "record_count": len(pr_result.records),
                "raw_items_seen": pr_result.raw_items_seen,
                "skipped_items": pr_result.skipped_items,
                "duplicate_items_skipped": pr_result.duplicate_items_skipped,
                "merged_count": pr_merged,
                "provisional_bug_candidates": pr_bug_candidates,
                "prs_with_cross_references": pr_refs,
                "prs_with_fixing_references": pr_fixing_refs,
            },
            "rate_limit": {
                "remaining": service.last_rate_limit_remaining,
                "reset_epoch": service.last_rate_limit_reset_epoch,
            },
            "warnings": warnings,
        },
        artifacts=[issues_path, prs_path],
        notes=notes,
    )

    return GitHubAcquisitionSummary(
        repository=full_name,
        retrieval_status=overall_status,
        pagination_complete=pagination_complete,
        issues_count=len(issue_result.records),
        pull_requests_count=len(pr_result.records),
        issues_pages_fetched=issue_result.pages_fetched,
        pull_requests_pages_fetched=pr_result.pages_fetched,
        provisional_bug_issue_count=issue_bug_candidates,
        provisional_bug_pr_count=pr_bug_candidates,
        issues_path=str(issues_path),
        pull_requests_path=str(prs_path),
        manifest_path=str(manifest_path),
        warnings=warnings,
    )
