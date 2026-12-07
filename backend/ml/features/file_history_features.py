"""Point-in-time file history feature tracker strictly enforcing < t_c."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.features.developer_features import resolve_author_identity

_THIRTY_DAYS_SECONDS = 30 * 86400


@dataclass(slots=True)
class FileHistoryState:
    change_epochs: list[int] = field(default_factory=list)
    first_seen_epoch: int | None = None
    last_mod_epoch: int | None = None
    total_changes: int = 0
    total_churn: int = 0
    authors: set[str] = field(default_factory=set)
    # Confirmation timestamps of prior bug-inducing changes to this file (strictly < t_c at query).
    bug_inducing_confirm_epochs: list[int] = field(default_factory=list)
    # Timestamps of prior verified bug-fixing commits modifying this file (strictly < t_c at query).
    bug_fix_epochs: list[int] = field(default_factory=list)

    def clone_from(self, other: FileHistoryState) -> None:
        self.change_epochs = list(other.change_epochs)
        self.first_seen_epoch = other.first_seen_epoch
        self.last_mod_epoch = other.last_mod_epoch
        self.total_changes = other.total_changes
        self.total_churn = other.total_churn
        self.authors = set(other.authors)
        self.bug_inducing_confirm_epochs = list(other.bug_inducing_confirm_epochs)
        self.bug_fix_epochs = list(other.bug_fix_epochs)


class FileHistoryTracker:
    """Maintains per-file historical metrics with rename continuity strictly < t_c."""

    def __init__(self) -> None:
        self._files: dict[str, FileHistoryState] = {}

    def _lookup_prior_state(
        self, path: str, previous_path: str | None
    ) -> FileHistoryState | None:
        state = self._files.get(path)
        if state is None and previous_path:
            state = self._files.get(previous_path)
        return state

    def extract_features(
        self, commit: ExtractedCommitRecord
    ) -> tuple[dict[str, Any], int]:
        """Compute commit-level aggregated file-history features strictly < t_c.

        Returns ``(feature_dict, distinct_prior_contributors_across_changed_files)``.
        """
        t_c = int(commit.author_timestamp_epoch)
        window_start = t_c - _THIRTY_DAYS_SECONDS

        prev_changes_list: list[int] = []
        prev_bug_ind_list: list[int] = []
        days_since_list: list[float] = []
        prev_authors_count_list: list[int] = []
        hist_churn_list: list[int] = []
        hist_avg_churn_list: list[float] = []
        freq_30d_list: list[int] = []
        prior_bug_fix_list: list[int] = []
        contributors_union: set[str] = set()

        for cf in commit.changed_files:
            path = (cf.path or "").replace("\\", "/").strip()
            prev_path = (
                cf.previous_path.replace("\\", "/").strip()
                if cf.previous_path
                else None
            )
            state = self._lookup_prior_state(path, prev_path)
            if state is None or state.total_changes == 0:
                prev_changes_list.append(0)
                prev_bug_ind_list.append(0)
                prev_authors_count_list.append(0)
                hist_churn_list.append(0)
                freq_30d_list.append(0)
                prior_bug_fix_list.append(0)
                continue

            prev_changes_list.append(state.total_changes)
            confirmed_ind = sum(
                1 for ep in state.bug_inducing_confirm_epochs if ep < t_c
            )
            prev_bug_ind_list.append(confirmed_ind)

            if state.last_mod_epoch is not None:
                days_since_list.append((t_c - state.last_mod_epoch) / 86400.0)

            prev_authors_count_list.append(len(state.authors))
            contributors_union.update(state.authors)
            hist_churn_list.append(state.total_churn)
            hist_avg_churn_list.append(state.total_churn / state.total_changes)

            recent_30d = sum(1 for ep in state.change_epochs if window_start <= ep < t_c)
            freq_30d_list.append(recent_30d)

            prior_fixes = sum(1 for ep in state.bug_fix_epochs if ep < t_c)
            prior_bug_fix_list.append(prior_fixes)

        n_files = len(commit.changed_files)
        return (
            {
                "file_prev_changes_sum": sum(prev_changes_list),
                "file_prev_changes_mean": (
                    round(sum(prev_changes_list) / n_files, 6) if n_files else 0.0
                ),
                "file_prev_changes_max": max(prev_changes_list, default=0),
                "file_prev_bug_inducing_sum": sum(prev_bug_ind_list),
                "file_prev_bug_inducing_max": max(prev_bug_ind_list, default=0),
                "file_days_since_last_mod_min": (
                    round(min(days_since_list), 6) if days_since_list else None
                ),
                "file_days_since_last_mod_mean": (
                    round(sum(days_since_list) / len(days_since_list), 6)
                    if days_since_list
                    else None
                ),
                "file_prev_authors_mean": (
                    round(sum(prev_authors_count_list) / n_files, 6) if n_files else 0.0
                ),
                "file_prev_authors_max": max(prev_authors_count_list, default=0),
                "file_hist_churn_sum": sum(hist_churn_list),
                "file_hist_churn_mean": (
                    round(sum(hist_churn_list) / n_files, 6) if n_files else 0.0
                ),
                "file_hist_churn_max": max(hist_churn_list, default=0),
                "file_hist_avg_churn_mean": (
                    round(sum(hist_avg_churn_list) / len(hist_avg_churn_list), 6)
                    if hist_avg_churn_list
                    else None
                ),
                "file_hist_avg_churn_max": (
                    round(max(hist_avg_churn_list), 6) if hist_avg_churn_list else None
                ),
                "file_hist_change_freq_30d_sum": sum(freq_30d_list),
                "file_hist_change_freq_30d_max": max(freq_30d_list, default=0),
                "file_prior_bug_fix_sum": sum(prior_bug_fix_list),
                "file_prior_bug_fix_max": max(prior_bug_fix_list, default=0),
            },
            len(contributors_union),
        )

    def commit_update(
        self,
        commit: ExtractedCommitRecord,
        *,
        bug_inducing_file_confirm_epochs: dict[str, int] | None = None,
        is_verified_bug_fix: bool = False,
    ) -> None:
        """Advance file history state after extraction for timestamp T completes."""
        t_c = int(commit.author_timestamp_epoch)
        author_key, _ = resolve_author_identity(commit)
        ind_map = bug_inducing_file_confirm_epochs or {}

        for cf in commit.changed_files:
            path = (cf.path or "").replace("\\", "/").strip()
            if not path:
                continue
            prev_path = (
                cf.previous_path.replace("\\", "/").strip()
                if cf.previous_path
                else None
            )

            state = self._files.get(path)
            if state is None:
                state = FileHistoryState()
                if cf.status == "renamed" and prev_path and prev_path in self._files:
                    state.clone_from(self._files[prev_path])
                self._files[path] = state

            churn = max(0, int(cf.additions)) + max(0, int(cf.deletions))
            state.total_changes += 1
            state.total_churn += churn
            state.change_epochs.append(t_c)
            if state.first_seen_epoch is None or t_c < state.first_seen_epoch:
                state.first_seen_epoch = t_c
            if state.last_mod_epoch is None or t_c > state.last_mod_epoch:
                state.last_mod_epoch = t_c
            state.authors.add(author_key)

            # Check either current or renamed previous_path for SZZ blame on this commit
            confirm_ep = ind_map.get(path) or (ind_map.get(prev_path) if prev_path else None)
            if confirm_ep is not None:
                state.bug_inducing_confirm_epochs.append(int(confirm_ep))

            if is_verified_bug_fix:
                state.bug_fix_epochs.append(t_c)
