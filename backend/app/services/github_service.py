from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import re
import time
from typing import Any, Callable
import httpx

from app.services.bug_candidate import (
    EXPLICIT_BUG_LABELS,
    classify_bug_candidate,
    is_bug_label_present,
)

DEFAULT_BUG_LABELS = EXPLICIT_BUG_LABELS

_RETRYABLE_STATUS_CODES = frozenset({500, 502, 503, 504})

_FIX_REF_RE = re.compile(
    r"(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?)\s*:?\s*#(\d+)",
    re.IGNORECASE,
)
_GENERIC_REF_RE = re.compile(r"(?:^|[\s(\[])#(\d+)\b")


class GitHubAPIError(RuntimeError):
    """Raised when GitHub REST API requests fail or return non-success status."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.status_code = status_code
        super().__init__(message)


class GitHubRateLimitError(GitHubAPIError):
    """Raised when GitHub API rate limit is exhausted."""

    def __init__(self, message: str, reset_epoch: int | None = None) -> None:
        self.reset_epoch = reset_epoch
        super().__init__(message, status_code=403)


@dataclass(slots=True)
class GitHubIssueRecord:
    issue_number: int
    title: str
    state: str
    labels: list[str]
    is_bug_labeled: bool
    is_pull_request: bool
    created_at: str
    closed_at: str | None
    html_url: str
    referenced_issues: list[int]
    github_id: int | None = None
    repository_full_name: str = ""
    body: str = ""
    updated_at: str | None = None
    milestone: str | None = None
    is_bug_candidate: bool = False
    bug_candidate_status: str = "not_bug_candidate"
    bug_candidate_reason: str = "not_evaluated"
    matched_signals: list[str] = field(default_factory=list)
    fixing_issue_references: list[int] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class GitHubPullRequestRecord:
    pr_number: int
    repository_full_name: str
    title: str
    body: str
    state: str
    labels: list[str]
    is_bug_labeled: bool
    is_bug_candidate: bool
    bug_candidate_status: str
    bug_candidate_reason: str
    matched_signals: list[str]
    created_at: str
    updated_at: str | None
    closed_at: str | None
    merged_at: str | None
    merge_commit_sha: str | None
    html_url: str
    milestone: str | None
    referenced_issues: list[int]
    fixing_issue_references: list[int]
    github_id: int | None = None
    head_ref: str | None = None
    base_ref: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PaginatedFetchResult:
    records: list[Any]
    pages_fetched: int
    pagination_complete: bool
    status: str
    warnings: list[str]
    rate_limit_remaining: int | None
    rate_limit_reset_epoch: int | None
    raw_items_seen: int = 0
    skipped_items: int = 0
    duplicate_items_skipped: int = 0


def extract_issue_references(text: str) -> list[int]:
    """Extract referenced GitHub issue/PR numbers from text in deterministic order."""
    if not text:
        return []
    seen: set[int] = set()
    ordered: list[int] = []
    for pattern in (_FIX_REF_RE, _GENERIC_REF_RE):
        for match in pattern.finditer(text):
            num = int(match.group(1))
            if num not in seen:
                seen.add(num)
                ordered.append(num)
    return ordered


def extract_fixing_issue_references(commit_message: str) -> list[int]:
    """Extract explicit fix/close/resolve issue references from a commit message."""
    if not commit_message:
        return []
    seen: set[int] = set()
    ordered: list[int] = []
    for match in _FIX_REF_RE.finditer(commit_message):
        num = int(match.group(1))
        if num not in seen:
            seen.add(num)
            ordered.append(num)
    return ordered


def _parse_next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        segs = [s.strip() for s in part.split(";")]
        if len(segs) >= 2 and 'rel="next"' in segs[1:]:
            url_part = segs[0]
            if url_part.startswith("<") and url_part.endswith(">"):
                return url_part[1:-1]
    return None


def _extract_label_names(raw_labels: Any) -> list[str]:
    if not isinstance(raw_labels, list):
        return []
    names: list[str] = []
    for lbl in raw_labels:
        if isinstance(lbl, dict):
            name = lbl.get("name")
            if name:
                names.append(str(name))
        elif isinstance(lbl, str) and lbl.strip():
            names.append(lbl.strip())
    return names


def _extract_milestone_title(raw_milestone: Any) -> str | None:
    if isinstance(raw_milestone, dict):
        title = raw_milestone.get("title")
        return str(title) if title else None
    return None


def _parse_int_header(value: str | None) -> int | None:
    if value is not None and value.isdigit():
        return int(value)
    return None


class GitHubService:
    """Thin, rate-limit-aware GitHub REST API v3 client with safe retries."""

    def __init__(
        self,
        token: str | None = None,
        *,
        base_url: str = "https://api.github.com",
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        sleep_fn: Callable[[float], None] = time.sleep,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff_seconds = max(0.0, float(retry_backoff_seconds))
        self._sleep = sleep_fn
        self.last_rate_limit_remaining: int | None = None
        self.last_rate_limit_reset_epoch: int | None = None
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "codechange-intelligence/0.1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token and token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"

        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout_seconds,
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> GitHubService:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def _request_json(
        self, url: str, params: dict[str, Any] | None = None
    ) -> tuple[Any, httpx.Headers]:
        attempts = self.max_retries + 1
        for attempt in range(attempts):
            try:
                response = self._client.get(url, params=params)
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt < self.max_retries:
                    if self.retry_backoff_seconds > 0:
                        self._sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                raise GitHubAPIError(
                    f"GitHub network request failed after {attempts} attempts: {exc}"
                ) from exc
            except httpx.HTTPError as exc:
                raise GitHubAPIError(f"GitHub network request failed: {exc}") from exc

            remaining = _parse_int_header(response.headers.get("X-RateLimit-Remaining"))
            reset_epoch = _parse_int_header(response.headers.get("X-RateLimit-Reset"))
            if remaining is not None:
                self.last_rate_limit_remaining = remaining
            if reset_epoch is not None:
                self.last_rate_limit_reset_epoch = reset_epoch

            if response.status_code in _RETRYABLE_STATUS_CODES:
                if attempt < self.max_retries:
                    if self.retry_backoff_seconds > 0:
                        self._sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                raise GitHubAPIError(
                    f"GitHub API temporary error {response.status_code} after {attempts} attempts.",
                    status_code=response.status_code,
                )

            if response.status_code in (403, 429):
                try:
                    detail = response.json().get("message", response.text)
                except ValueError:
                    detail = response.text
                is_rate_limit = remaining == 0 or "rate limit" in str(detail).lower()
                if is_rate_limit:
                    reset_note = (
                        datetime.fromtimestamp(reset_epoch, tz=timezone.utc).isoformat()
                        if reset_epoch
                        else "unknown"
                    )
                    raise GitHubRateLimitError(
                        f"GitHub API rate limit exhausted (resets at {reset_note}): {detail}",
                        reset_epoch=reset_epoch,
                    )
                raise GitHubAPIError(
                    f"GitHub API error {response.status_code}: {detail}",
                    status_code=response.status_code,
                )

            if response.status_code >= 300:
                try:
                    detail = response.json().get("message", response.text)
                except ValueError:
                    detail = response.text
                raise GitHubAPIError(
                    f"GitHub API error {response.status_code}: {detail}",
                    status_code=response.status_code,
                )

            return response.json(), response.headers

        raise GitHubAPIError("GitHub request failed unexpectedly without response.")

    def fetch_rate_limit(self) -> dict[str, Any]:
        """Fetch current GitHub REST API rate limit status without exposing tokens."""
        data, _headers = self._request_json("/rate_limit")
        resources = data.get("resources") if isinstance(data, dict) else {}
        core = resources.get("core") if isinstance(resources, dict) else {}
        limit_val = core.get("limit")
        return {
            "limit": limit_val,
            "remaining": core.get("remaining"),
            "used": core.get("used"),
            "reset": core.get("reset"),
            "authenticated_tier": bool(isinstance(limit_val, int) and limit_val > 60),
        }

    def fetch_repository_metadata(self, owner: str, repo: str) -> dict[str, Any]:
        """Fetch repository metadata including license, default branch, and issue availability."""
        data, _headers = self._request_json(f"/repos/{owner}/{repo}")
        license_info = data.get("license") or {}
        return {
            "full_name": data.get("full_name", f"{owner}/{repo}"),
            "default_branch": data.get("default_branch"),
            "license_spdx": license_info.get("spdx_id"),
            "license_name": license_info.get("name"),
            "has_issues": bool(data.get("has_issues", False)),
            "open_issues_count": data.get("open_issues_count"),
            "created_at": data.get("created_at"),
            "pushed_at": data.get("pushed_at"),
            "language": data.get("language"),
            "stargazers_count": data.get("stargazers_count"),
            "archived": bool(data.get("archived", False)),
        }

    def _paginate_collection(
        self,
        *,
        endpoint_url: str,
        base_params: dict[str, Any],
        entity_label: str,
        parse_item: Callable[[dict[str, Any]], tuple[int, Any] | None],
        max_pages: int | None = 10,
        start_page: int = 1,
        allow_partial: bool = True,
        existing_numbers: set[int] | None = None,
        existing_github_ids: set[int] | None = None,
        stop_at_known_number: int | None = None,
        ensure_overlap_min_number: int | None = None,
    ) -> PaginatedFetchResult:
        """Generic paginated GitHub fetcher with deduplication and incremental resume."""
        unlimited = max_pages is None or max_pages <= 0
        page_cursor = max(1, int(start_page))
        next_url: str | None = endpoint_url
        params: dict[str, Any] | None = dict(base_params)
        if page_cursor > 1:
            params["page"] = page_cursor

        collected: list[Any] = []
        seen_numbers: set[int] = set(existing_numbers or ())
        seen_github_ids: set[int] = set(existing_github_ids or ())
        warnings: list[str] = []
        pages_fetched = 0
        raw_items_seen = 0
        skipped_items = 0
        duplicate_items_skipped = 0
        status = "complete"
        pagination_complete = True
        verified_overlap = ensure_overlap_min_number is None or page_cursor <= 1

        while next_url and (unlimited or pages_fetched < int(max_pages)):
            try:
                payload, headers = self._request_json(next_url, params=params)
            except GitHubRateLimitError as exc:
                if not allow_partial:
                    raise
                status = "partial_rate_limited"
                pagination_complete = False
                warnings.append(str(exc))
                break
            except GitHubAPIError as exc:
                if not allow_partial:
                    raise
                status = "partial_error"
                pagination_complete = False
                warnings.append(str(exc))
                break

            pages_fetched += 1

            if not isinstance(payload, list):
                pagination_complete = False
                status = "partial_unexpected_payload"
                warnings.append(
                    f"Expected JSON list payload from GitHub {entity_label} endpoint."
                )
                break

            # When resuming from a previous page > 1, ensure there is no gap
            # below the previously saved oldest item before committing records.
            if not verified_overlap and payload:
                page_numbers = [
                    int(item["number"])
                    for item in payload
                    if isinstance(item, dict) and "number" in item
                ]
                if (
                    page_numbers
                    and ensure_overlap_min_number is not None
                    and max(page_numbers) < ensure_overlap_min_number
                    and page_cursor > 1
                ):
                    page_cursor -= 1
                    next_url = endpoint_url
                    params = dict(base_params)
                    params["page"] = page_cursor
                    continue
                verified_overlap = True

            params = None

            page_max_num: int | None = None
            page_had_unseen = False

            for item in payload:
                if not isinstance(item, dict) or "number" not in item:
                    skipped_items += 1
                    continue
                raw_items_seen += 1
                item_num = int(item["number"])
                if page_max_num is None or item_num > page_max_num:
                    page_max_num = item_num

                raw_gid = item.get("id")
                gid = int(raw_gid) if isinstance(raw_gid, int) else None

                if (gid is not None and gid in seen_github_ids) or (
                    item_num in seen_numbers
                ):
                    duplicate_items_skipped += 1
                    continue

                parsed = parse_item(item)
                if parsed is None:
                    skipped_items += 1
                    continue

                record_num, record = parsed
                seen_numbers.add(record_num)
                if gid is not None:
                    seen_github_ids.add(gid)
                collected.append(record)
                page_had_unseen = True

            next_url = _parse_next_link(headers.get("Link"))

            # Head catch-up mode stops cleanly once the stream enters already-seen IDs
            # with no newly created items above stop_at_known_number on this page.
            if (
                stop_at_known_number is not None
                and page_max_num is not None
                and page_max_num <= stop_at_known_number
                and not page_had_unseen
            ):
                next_url = None
                break

        if next_url and status == "complete":
            pagination_complete = False
            status = "partial_max_pages"
            warnings.append(
                f"{entity_label.capitalize()} pagination stopped at configured max_pages={max_pages}; more pages remain."
            )

        return PaginatedFetchResult(
            records=collected,
            pages_fetched=pages_fetched,
            pagination_complete=pagination_complete,
            status=status,
            warnings=warnings,
            rate_limit_remaining=self.last_rate_limit_remaining,
            rate_limit_reset_epoch=self.last_rate_limit_reset_epoch,
            raw_items_seen=raw_items_seen,
            skipped_items=skipped_items,
            duplicate_items_skipped=duplicate_items_skipped,
        )

    def fetch_issues_paginated(
        self,
        owner: str,
        repo: str,
        *,
        state: str = "all",
        per_page: int = 100,
        max_pages: int | None = 10,
        start_page: int = 1,
        labels: str | None = None,
        exclude_pull_requests: bool = True,
        allow_partial: bool = True,
        existing_numbers: set[int] | None = None,
        existing_github_ids: set[int] | None = None,
        stop_at_known_number: int | None = None,
        ensure_overlap_min_number: int | None = None,
    ) -> PaginatedFetchResult:
        """Fetch paginated issues with bug-candidate assessment and partial-state metadata."""
        full_name = f"{owner}/{repo}"
        base_params: dict[str, Any] = {
            "state": state,
            "per_page": min(max(per_page, 1), 100),
            "sort": "created",
            "direction": "desc",
        }
        if labels:
            base_params["labels"] = labels

        def parse_issue(item: dict[str, Any]) -> tuple[int, GitHubIssueRecord] | None:
            is_pr = "pull_request" in item and item["pull_request"] is not None
            if exclude_pull_requests and is_pr:
                return None

            issue_number = int(item["number"])
            raw_gid = item.get("id")
            gid = int(raw_gid) if isinstance(raw_gid, int) else None
            label_names = _extract_label_names(item.get("labels"))
            title = str(item.get("title") or "")
            body = str(item.get("body") or "")
            issue_state = str(item.get("state") or "open")
            combined_text = f"{title}\n{body}"
            assessment = classify_bug_candidate(
                label_names,
                title=title,
                body=body,
                state=issue_state,
            )
            record = GitHubIssueRecord(
                issue_number=issue_number,
                github_id=gid,
                repository_full_name=full_name,
                title=title,
                body=body,
                state=issue_state,
                labels=assessment.original_labels,
                is_bug_labeled=assessment.is_bug_labeled,
                is_bug_candidate=assessment.is_bug_candidate,
                bug_candidate_status=assessment.bug_candidate_status,
                bug_candidate_reason=assessment.bug_candidate_reason,
                matched_signals=assessment.matched_signals,
                is_pull_request=is_pr,
                created_at=str(item.get("created_at") or ""),
                updated_at=item.get("updated_at"),
                closed_at=item.get("closed_at"),
                html_url=str(item.get("html_url") or ""),
                milestone=_extract_milestone_title(item.get("milestone")),
                referenced_issues=extract_issue_references(combined_text),
                fixing_issue_references=extract_fixing_issue_references(combined_text),
            )
            return issue_number, record

        return self._paginate_collection(
            endpoint_url=f"/repos/{owner}/{repo}/issues",
            base_params=base_params,
            entity_label="issues",
            parse_item=parse_issue,
            max_pages=max_pages,
            start_page=start_page,
            allow_partial=allow_partial,
            existing_numbers=existing_numbers,
            existing_github_ids=existing_github_ids,
            stop_at_known_number=stop_at_known_number,
            ensure_overlap_min_number=ensure_overlap_min_number,
        )

    def fetch_issues(
        self,
        owner: str,
        repo: str,
        *,
        state: str = "all",
        per_page: int = 100,
        max_pages: int = 10,
        labels: str | None = None,
    ) -> list[GitHubIssueRecord]:
        """Fetch paginated issues from a GitHub repository (backward-compatible API)."""
        result = self.fetch_issues_paginated(
            owner,
            repo,
            state=state,
            per_page=per_page,
            max_pages=max_pages,
            labels=labels,
            exclude_pull_requests=False,
            allow_partial=False,
        )
        return list(result.records)

    def fetch_pull_requests_paginated(
        self,
        owner: str,
        repo: str,
        *,
        state: str = "all",
        per_page: int = 100,
        max_pages: int | None = 10,
        start_page: int = 1,
        allow_partial: bool = True,
        existing_numbers: set[int] | None = None,
        existing_github_ids: set[int] | None = None,
        stop_at_known_number: int | None = None,
        ensure_overlap_min_number: int | None = None,
    ) -> PaginatedFetchResult:
        """Fetch paginated pull requests with merge metadata and issue cross-references."""
        full_name = f"{owner}/{repo}"
        base_params: dict[str, Any] = {
            "state": state,
            "per_page": min(max(per_page, 1), 100),
            "sort": "created",
            "direction": "desc",
        }

        def parse_pr(item: dict[str, Any]) -> tuple[int, GitHubPullRequestRecord]:
            pr_number = int(item["number"])
            raw_gid = item.get("id")
            gid = int(raw_gid) if isinstance(raw_gid, int) else None
            label_names = _extract_label_names(item.get("labels"))
            title = str(item.get("title") or "")
            body = str(item.get("body") or "")
            pr_state = str(item.get("state") or "open")
            combined_text = f"{title}\n{body}"
            assessment = classify_bug_candidate(
                label_names,
                title=title,
                body=body,
                state=pr_state,
            )
            head_obj = item.get("head") if isinstance(item.get("head"), dict) else {}
            base_obj = item.get("base") if isinstance(item.get("base"), dict) else {}

            record = GitHubPullRequestRecord(
                pr_number=pr_number,
                github_id=gid,
                repository_full_name=full_name,
                title=title,
                body=body,
                state=pr_state,
                labels=assessment.original_labels,
                is_bug_labeled=assessment.is_bug_labeled,
                is_bug_candidate=assessment.is_bug_candidate,
                bug_candidate_status=assessment.bug_candidate_status,
                bug_candidate_reason=assessment.bug_candidate_reason,
                matched_signals=assessment.matched_signals,
                created_at=str(item.get("created_at") or ""),
                updated_at=item.get("updated_at"),
                closed_at=item.get("closed_at"),
                merged_at=item.get("merged_at"),
                merge_commit_sha=item.get("merge_commit_sha"),
                html_url=str(item.get("html_url") or ""),
                milestone=_extract_milestone_title(item.get("milestone")),
                referenced_issues=extract_issue_references(combined_text),
                fixing_issue_references=extract_fixing_issue_references(combined_text),
                head_ref=head_obj.get("ref"),
                base_ref=base_obj.get("ref"),
            )
            return pr_number, record

        return self._paginate_collection(
            endpoint_url=f"/repos/{owner}/{repo}/pulls",
            base_params=base_params,
            entity_label="pull requests",
            parse_item=parse_pr,
            max_pages=max_pages,
            start_page=start_page,
            allow_partial=allow_partial,
            existing_numbers=existing_numbers,
            existing_github_ids=existing_github_ids,
            stop_at_known_number=stop_at_known_number,
            ensure_overlap_min_number=ensure_overlap_min_number,
        )
