"""Point-in-time developer history feature tracker strictly enforcing < t_c."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from ml.datasets.git_extractor import ExtractedCommitRecord

_THIRTY_DAYS_SECONDS = 30 * 86400


def resolve_author_identity(commit: ExtractedCommitRecord) -> tuple[str, str]:
    """Return stable `(author_key, identity_source)` preferring email over display name."""
    email = (commit.author_email or "").strip().lower()
    if email:
        return email, "author_email"
    name = (commit.author_name or "").strip().lower()
    if name:
        return f"name:{name}", "author_name_fallback"
    return "unknown_author", "missing_identity"


@dataclass(slots=True)
class AuthorHistoryState:
    commit_epochs: deque[int] = field(default_factory=deque)
    first_commit_epoch: int | None = None
    last_commit_epoch: int | None = None
    total_commits: int = 0
    # Stores confirmation timestamp of each prior bug-inducing commit authored by this developer.
    bug_inducing_confirm_epochs: list[int] = field(default_factory=list)
    touched_files: set[str] = field(default_factory=set)
    file_touch_counts: dict[str, int] = field(default_factory=dict)


class DeveloperHistoryTracker:
    """Maintains historical developer statistics strictly prior to prediction timestamp t_c."""

    def __init__(self) -> None:
        self._authors: dict[str, AuthorHistoryState] = {}

    def get_author_file_counts(self, author_key: str) -> dict[str, int]:
        state = self._authors.get(author_key)
        return dict(state.file_touch_counts) if state else {}

    def extract_features(
        self,
        commit: ExtractedCommitRecord,
        *,
        file_prev_authors_union_count: int,
    ) -> dict[str, Any]:
        """Compute historical developer features strictly using commits < t_c."""
        t_c = int(commit.author_timestamp_epoch)
        author_key, _id_source = resolve_author_identity(commit)
        state = self._authors.get(author_key)

        if state is None or state.total_commits == 0:
            return {
                "author_prev_commit_count": 0,
                "author_prev_bug_inducing_count": 0,
                "author_prev_commits_30d": 0,
                "author_prev_commit_freq_per_day": 0.0,
                "author_days_since_prev_commit": None,
                "author_prev_modified_files_count": 0,
                "changed_files_distinct_prev_contributors": file_prev_authors_union_count,
            }

        window_start = t_c - _THIRTY_DAYS_SECONDS
        recent_30d = sum(1 for ep in state.commit_epochs if window_start <= ep < t_c)

        tenure_days = (
            max((t_c - state.first_commit_epoch) / 86400.0, 1.0)
            if state.first_commit_epoch is not None
            else 1.0
        )
        freq_per_day = round(state.total_commits / tenure_days, 6)

        days_since_prev = (
            round((t_c - state.last_commit_epoch) / 86400.0, 6)
            if state.last_commit_epoch is not None
            else None
        )

        # Only count prior bug-inducing commits whose confirming fix commit already occurred < t_c.
        confirmed_prior_bugs = sum(
            1 for fix_ep in state.bug_inducing_confirm_epochs if fix_ep < t_c
        )

        return {
            "author_prev_commit_count": state.total_commits,
            "author_prev_bug_inducing_count": confirmed_prior_bugs,
            "author_prev_commits_30d": recent_30d,
            "author_prev_commit_freq_per_day": freq_per_day,
            "author_days_since_prev_commit": days_since_prev,
            "author_prev_modified_files_count": len(state.touched_files),
            "changed_files_distinct_prev_contributors": file_prev_authors_union_count,
        }

    def commit_update(
        self,
        commit: ExtractedCommitRecord,
        *,
        bug_inducing_confirm_epoch: int | None = None,
    ) -> None:
        """Advance developer history after all commits at timestamp T are extracted."""
        t_c = int(commit.author_timestamp_epoch)
        author_key, _ = resolve_author_identity(commit)
        state = self._authors.setdefault(author_key, AuthorHistoryState())

        state.total_commits += 1
        state.commit_epochs.append(t_c)
        if state.first_commit_epoch is None or t_c < state.first_commit_epoch:
            state.first_commit_epoch = t_c
        if state.last_commit_epoch is None or t_c > state.last_commit_epoch:
            state.last_commit_epoch = t_c

        if bug_inducing_confirm_epoch is not None:
            state.bug_inducing_confirm_epochs.append(int(bug_inducing_confirm_epoch))

        for cf in commit.changed_files:
            path = (cf.path or "").replace("\\", "/").strip()
            if path:
                state.touched_files.add(path)
                state.file_touch_counts[path] = state.file_touch_counts.get(path, 0) + 1
