"""Orchestration layer for Phase 8.3 GitHub issue & PR acquisition with incremental resume."""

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

ACQUISITION_SCRIPT_VERSION = "0.3.0"


@dataclass(slots=True)
class GitHubAcquisitionSummary:
    repository: str
    retrieval_status: str
    pagination_complete: bool
    authenticated: bool
    issues_count: int
    pull_requests_count: int
    preserved_issues_count: int
    preserved_pull_requests_count: int
    newly_appended_issues: int
    newly_appended_pull_requests: int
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


def _load_existing_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            records.append(json.loads(stripped))
    return records


def _load_existing_manifest(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def _write_or_append_jsonl(path: Path, records: list[Any], *, append: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if append and path.exists():
        if not records:
            return
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            for record in records:
                payload = record.to_dict() if hasattr(record, "to_dict") else dict(record)
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return

    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            payload = record.to_dict() if hasattr(record, "to_dict") else dict(record)
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _combine_status(
    issues_complete: bool,
    issues_status: str,
    prs_complete: bool,
    prs_status: str,
    metadata_warning: str | None,
) -> tuple[str, bool]:
    complete = issues_complete and prs_complete and (metadata_warning is None)
    if complete:
        return "complete", True

    statuses = {issues_status, prs_status}
    if "partial_rate_limited" in statuses:
        return "partial_rate_limited", False
    if "partial_error" in statuses or "partial_unexpected_payload" in statuses:
        return "partial_error", False
    if "partial_max_pages" in statuses:
        return "partial_max_pages", False
    return "partial", False


def _merge_stream_results(
    parts: list[PaginatedFetchResult],
) -> tuple[list[Any], int, bool, str, list[str], int, int, int]:
    all_records: list[Any] = []
    pages_fetched = 0
    raw_items_seen = 0
    skipped_items = 0
    duplicate_items_skipped = 0
    warnings: list[str] = []
    pagination_complete = True
    status = "complete"

    for part in parts:
        all_records.extend(part.records)
        pages_fetched += part.pages_fetched
        raw_items_seen += part.raw_items_seen
        skipped_items += part.skipped_items
        duplicate_items_skipped += part.duplicate_items_skipped
        warnings.extend(part.warnings)
        if not part.pagination_complete:
            pagination_complete = False
            status = part.status

    return (
        all_records,
        pages_fetched,
        pagination_complete,
        status,
        warnings,
        raw_items_seen,
        skipped_items,
        duplicate_items_skipped,
    )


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
    max_issue_pages: int | None = 0,
    max_pr_pages: int | None = 0,
    fresh: bool = False,
) -> GitHubAcquisitionSummary:
    """Fetch issues & PRs with incremental resume, preserving prior JSONL records."""
    full_name = f"{owner}/{repo}"
    output_dir.mkdir(parents=True, exist_ok=True)

    issues_path = output_dir / "issues.jsonl"
    prs_path = output_dir / "pull_requests.jsonl"

    existing_issues = [] if fresh else _load_existing_jsonl(issues_path)
    existing_prs = [] if fresh else _load_existing_jsonl(prs_path)
    prev_manifest = None if fresh else _load_existing_manifest(manifest_path)

    existing_issue_nums = {
        int(r["issue_number"]) for r in existing_issues if "issue_number" in r
    }
    existing_issue_gids = {
        int(r["github_id"]) for r in existing_issues if r.get("github_id") is not None
    }
    existing_pr_nums = {int(r["pr_number"]) for r in existing_prs if "pr_number" in r}
    existing_pr_gids = {
        int(r["github_id"]) for r in existing_prs if r.get("github_id") is not None
    }

    prev_params = (
        prev_manifest.get("parameters", {}) if isinstance(prev_manifest, dict) else {}
    )
    prev_issues_meta = prev_params.get("issues", {})
    prev_prs_meta = prev_params.get("pull_requests", {})
    prev_per_page = int(prev_params.get("per_page") or per_page)

    rate_limit_before: dict[str, Any] | None = None
    rate_limit_warning: str | None = None
    try:
        rate_limit_before = service.fetch_rate_limit()
    except GitHubAPIError as exc:
        if exc.status_code == 401:
            raise
        if exc.status_code != 404:
            rate_limit_warning = f"Rate-limit probe failed: {exc}"

    repo_metadata: dict[str, Any] | None = None
    metadata_warning: str | None = None
    try:
        repo_metadata = service.fetch_repository_metadata(owner, repo)
    except (GitHubRateLimitError, GitHubAPIError) as exc:
        if exc.status_code == 401:
            raise
        metadata_warning = f"Repository metadata request failed: {exc}"

    issue_limit = None if (max_issue_pages is None or max_issue_pages <= 0) else max_issue_pages
    pr_limit = None if (max_pr_pages is None or max_pr_pages <= 0) else max_pr_pages

    # Track previous bounds for incremental head + tail resumption.
    prev_max_global = max(
        [max(existing_issue_nums, default=0), max(existing_pr_nums, default=0)]
    )
    prev_min_issue = min(existing_issue_nums) if existing_issue_nums else None
    prev_min_pr = min(existing_pr_nums) if existing_pr_nums else None

    issue_parts: list[PaginatedFetchResult] = []
    resumed_from_issue_page = 1
    if existing_issues:
        # 1) Quick head catch-up for newly created issues since previous run
        head_issues = service.fetch_issues_paginated(
            owner,
            repo,
            state=state,
            per_page=per_page,
            max_pages=issue_limit,
            start_page=1,
            exclude_pull_requests=True,
            allow_partial=True,
            existing_numbers=existing_issue_nums,
            existing_github_ids=existing_issue_gids,
            stop_at_known_number=prev_max_global if prev_max_global > 0 else None,
        )
        issue_parts.append(head_issues)
        seen_nums_after_head = existing_issue_nums | {
            r.issue_number for r in head_issues.records
        }
        seen_gids_after_head = existing_issue_gids | {
            r.github_id for r in head_issues.records if r.github_id is not None
        }

        prev_issues_done = bool(prev_issues_meta.get("pagination_complete", False))
        prev_issue_pages = int(prev_issues_meta.get("pages_fetched") or 0)
        if not prev_issues_done:
            resumed_from_issue_page = (
                max(1, prev_issue_pages)
                if prev_per_page == per_page and prev_issue_pages > 0
                else 1
            )
            rem_issue_limit = (
                None
                if issue_limit is None
                else max(0, issue_limit - head_issues.pages_fetched)
            )
            if rem_issue_limit is None or rem_issue_limit > 0:
                tail_issues = service.fetch_issues_paginated(
                    owner,
                    repo,
                    state=state,
                    per_page=per_page,
                    max_pages=rem_issue_limit,
                    start_page=resumed_from_issue_page,
                    exclude_pull_requests=True,
                    allow_partial=True,
                    existing_numbers=seen_nums_after_head,
                    existing_github_ids=seen_gids_after_head,
                    ensure_overlap_min_number=prev_min_issue,
                )
                issue_parts.append(tail_issues)
    else:
        issue_parts.append(
            service.fetch_issues_paginated(
                owner,
                repo,
                state=state,
                per_page=per_page,
                max_pages=issue_limit,
                start_page=1,
                exclude_pull_requests=True,
                allow_partial=True,
            )
        )

    pr_parts: list[PaginatedFetchResult] = []
    resumed_from_pr_page = 1
    if existing_prs:
        head_prs = service.fetch_pull_requests_paginated(
            owner,
            repo,
            state=state,
            per_page=per_page,
            max_pages=pr_limit,
            start_page=1,
            allow_partial=True,
            existing_numbers=existing_pr_nums,
            existing_github_ids=existing_pr_gids,
            stop_at_known_number=max(existing_pr_nums, default=0) or None,
        )
        pr_parts.append(head_prs)
        seen_pr_nums_after_head = existing_pr_nums | {
            r.pr_number for r in head_prs.records
        }
        seen_pr_gids_after_head = existing_pr_gids | {
            r.github_id for r in head_prs.records if r.github_id is not None
        }

        prev_prs_done = bool(prev_prs_meta.get("pagination_complete", False))
        prev_pr_pages = int(prev_prs_meta.get("pages_fetched") or 0)
        if not prev_prs_done:
            resumed_from_pr_page = (
                max(1, prev_pr_pages)
                if prev_per_page == per_page and prev_pr_pages > 0
                else 1
            )
            rem_pr_limit = (
                None if pr_limit is None else max(0, pr_limit - head_prs.pages_fetched)
            )
            if rem_pr_limit is None or rem_pr_limit > 0:
                tail_prs = service.fetch_pull_requests_paginated(
                    owner,
                    repo,
                    state=state,
                    per_page=per_page,
                    max_pages=rem_pr_limit,
                    start_page=resumed_from_pr_page,
                    allow_partial=True,
                    existing_numbers=seen_pr_nums_after_head,
                    existing_github_ids=seen_pr_gids_after_head,
                    ensure_overlap_min_number=prev_min_pr,
                )
                pr_parts.append(tail_prs)
    else:
        pr_parts.append(
            service.fetch_pull_requests_paginated(
                owner,
                repo,
                state=state,
                per_page=per_page,
                max_pages=pr_limit,
                start_page=1,
                allow_partial=True,
            )
        )

    (
        new_issues,
        issue_pages_this_run,
        issues_complete,
        issues_status,
        issue_warnings,
        issue_raw_seen,
        issue_skipped,
        issue_dups,
    ) = _merge_stream_results(issue_parts)

    (
        new_prs,
        pr_pages_this_run,
        prs_complete,
        prs_status,
        pr_warnings,
        pr_raw_seen,
        pr_skipped,
        pr_dups,
    ) = _merge_stream_results(pr_parts)

    # Preserve previously acquired JSONL lines untouched by appending only new records.
    _write_or_append_jsonl(issues_path, new_issues, append=not fresh and issues_path.exists())
    _write_or_append_jsonl(prs_path, new_prs, append=not fresh and prs_path.exists())

    combined_issue_dicts = existing_issues + [r.to_dict() for r in new_issues]
    combined_pr_dicts = existing_prs + [r.to_dict() for r in new_prs]

    rate_limit_after: dict[str, Any] | None = None
    try:
        rate_limit_after = service.fetch_rate_limit()
    except GitHubAPIError:
        rate_limit_after = None

    warnings: list[str] = []
    if rate_limit_warning:
        warnings.append(rate_limit_warning)
    if metadata_warning:
        warnings.append(metadata_warning)
    warnings.extend(issue_warnings)
    warnings.extend(pr_warnings)

    overall_status, pagination_complete = _combine_status(
        issues_complete, issues_status, prs_complete, prs_status, metadata_warning
    )

    issue_bug_candidates = sum(
        1 for r in combined_issue_dicts if r.get("is_bug_candidate")
    )
    issue_bug_labeled = sum(1 for r in combined_issue_dicts if r.get("is_bug_labeled"))
    issue_refs = sum(1 for r in combined_issue_dicts if r.get("referenced_issues"))

    pr_bug_candidates = sum(1 for r in combined_pr_dicts if r.get("is_bug_candidate"))
    pr_merged = sum(1 for r in combined_pr_dicts if r.get("merged_at"))
    pr_refs = sum(1 for r in combined_pr_dicts if r.get("referenced_issues"))
    pr_fixing_refs = sum(
        1 for r in combined_pr_dicts if r.get("fixing_issue_references")
    )

    if existing_issues:
        tail_pages = issue_parts[1].pages_fetched if len(issue_parts) > 1 else 0
        total_issue_pages_known = (
            (resumed_from_issue_page - 1 + tail_pages)
            if tail_pages > 0
            else int(prev_issues_meta.get("pages_fetched") or 0)
        )
    else:
        total_issue_pages_known = issue_pages_this_run

    if existing_prs:
        tail_pr_pages = pr_parts[1].pages_fetched if len(pr_parts) > 1 else 0
        total_pr_pages_known = (
            (resumed_from_pr_page - 1 + tail_pr_pages)
            if tail_pr_pages > 0
            else int(prev_prs_meta.get("pages_fetched") or 0)
        )
    else:
        total_pr_pages_known = pr_pages_this_run

    notes = [
        "Issues and pull requests are stored in separate JSONL files; PR items returned by /issues are excluded from issues.jsonl to avoid duplication.",
        "Existing JSONL records are preserved and deduplicated using stable GitHub IDs and issue/PR numbers without rewriting prior records.",
        "Bug-candidate flags are provisional signals from explicit labels/title cues only; SZZ bug-introducing commit labeling has NOT been performed.",
    ]
    if not pagination_complete:
        notes.append(
            f"INCOMPLETE RETRIEVAL ({overall_status}): full GitHub history was NOT exhausted. Inspect warnings and page counts before downstream SZZ analysis."
        )

    effective_authenticated = bool(
        authenticated
        or (rate_limit_before and rate_limit_before.get("authenticated_tier"))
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
            "authenticated": effective_authenticated,
            "retrieval_status": overall_status,
            "pagination_complete": pagination_complete,
            "repository_metadata": repo_metadata,
            "incremental_resume": {
                "fresh_overwrite": fresh,
                "preserved_existing_issues": len(existing_issues),
                "preserved_existing_pull_requests": len(existing_prs),
                "newly_appended_issues": len(new_issues),
                "newly_appended_pull_requests": len(new_prs),
                "resumed_from_issue_page": resumed_from_issue_page,
                "resumed_from_pr_page": resumed_from_pr_page,
            },
            "issues": {
                "pages_fetched_this_run": issue_pages_this_run,
                "pages_fetched": total_issue_pages_known,
                "pagination_complete": issues_complete,
                "status": issues_status,
                "record_count": len(combined_issue_dicts),
                "raw_items_seen": issue_raw_seen,
                "skipped_items": issue_skipped,
                "duplicate_items_skipped": issue_dups,
                "provisional_bug_candidates": issue_bug_candidates,
                "explicit_bug_labeled": issue_bug_labeled,
                "issues_with_cross_references": issue_refs,
            },
            "pull_requests": {
                "pages_fetched_this_run": pr_pages_this_run,
                "pages_fetched": total_pr_pages_known,
                "pagination_complete": prs_complete,
                "status": prs_status,
                "record_count": len(combined_pr_dicts),
                "raw_items_seen": pr_raw_seen,
                "skipped_items": pr_skipped,
                "duplicate_items_skipped": pr_dups,
                "merged_count": pr_merged,
                "provisional_bug_candidates": pr_bug_candidates,
                "prs_with_cross_references": pr_refs,
                "prs_with_fixing_references": pr_fixing_refs,
            },
            "rate_limit": {
                "before": rate_limit_before,
                "after": rate_limit_after,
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
        authenticated=effective_authenticated,
        issues_count=len(combined_issue_dicts),
        pull_requests_count=len(combined_pr_dicts),
        preserved_issues_count=len(existing_issues),
        preserved_pull_requests_count=len(existing_prs),
        newly_appended_issues=len(new_issues),
        newly_appended_pull_requests=len(new_prs),
        issues_pages_fetched=total_issue_pages_known,
        pull_requests_pages_fetched=total_pr_pages_known,
        provisional_bug_issue_count=issue_bug_candidates,
        provisional_bug_pr_count=pr_bug_candidates,
        issues_path=str(issues_path),
        pull_requests_path=str(prs_path),
        manifest_path=str(manifest_path),
        warnings=warnings,
    )
