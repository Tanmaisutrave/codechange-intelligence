"""Point-in-time UTC temporal & repository activity features strictly < t_c."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any

from ml.datasets.git_extractor import ExtractedCommitRecord

_SEVEN_DAYS_SECONDS = 7 * 86400
_THIRTY_DAYS_SECONDS = 30 * 86400


class TemporalHistoryTracker:
    """Computes UTC commit timing and historical repo cadence strictly < t_c."""

    def __init__(self) -> None:
        self._total_commits: int = 0
        self._last_repo_commit_epoch: int | None = None
        self._recent_30d_epochs: deque[int] = deque()

    def extract_features(self, commit: ExtractedCommitRecord) -> dict[str, Any]:
        """Extract UTC temporal features and historical repo activity strictly < t_c."""
        t_c = int(commit.author_timestamp_epoch)
        dt_utc = datetime.fromtimestamp(t_c, tz=timezone.utc)
        hour_utc = dt_utc.hour
        day_of_week = dt_utc.weekday()  # Monday=0 .. Sunday=6
        is_weekend = int(day_of_week in (5, 6))

        days_since_prev = (
            round((t_c - self._last_repo_commit_epoch) / 86400.0, 6)
            if self._last_repo_commit_epoch is not None
            else None
        )

        # Prune expired timestamps older than 30 days relative to monotonic t_c batches
        cutoff_30d = t_c - _THIRTY_DAYS_SECONDS
        while self._recent_30d_epochs and self._recent_30d_epochs[0] < cutoff_30d:
            self._recent_30d_epochs.popleft()

        cutoff_7d = t_c - _SEVEN_DAYS_SECONDS
        commits_7d = sum(1 for ep in self._recent_30d_epochs if cutoff_7d <= ep < t_c)
        commits_30d = sum(1 for ep in self._recent_30d_epochs if cutoff_30d <= ep < t_c)

        return {
            "commit_hour_utc": hour_utc,
            "commit_day_of_week": day_of_week,
            "is_weekend": is_weekend,
            "days_since_prev_repo_commit": days_since_prev,
            "repo_hist_commit_count": self._total_commits,
            "repo_hist_commits_7d": commits_7d,
            "repo_hist_commits_30d": commits_30d,
        }

    def commit_update(self, commit: ExtractedCommitRecord) -> None:
        """Advance repository-wide temporal counters after timestamp T extraction."""
        t_c = int(commit.author_timestamp_epoch)
        self._total_commits += 1
        self._recent_30d_epochs.append(t_c)
        if self._last_repo_commit_epoch is None or t_c > self._last_repo_commit_epoch:
            self._last_repo_commit_epoch = t_c
