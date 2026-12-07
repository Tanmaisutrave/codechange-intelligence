"""Normalized Shannon change-entropy features for commit, directory, and developer history."""

from __future__ import annotations

import math
from pathlib import PurePosixPath
from typing import Any, Sequence

from ml.datasets.git_extractor import ExtractedCommitRecord


def normalized_shannon_entropy(counts: Sequence[int | float]) -> float:
    """Compute normalized Shannon entropy in [0.0, 1.0].

    Formula:
      H_norm = -sum(p_i * log2(p_i)) / log2(k),  p_i = c_i / sum(c)
    Returns 0.0 safely when there are <= 1 positive categories or zero total weight.
    """
    positives = [float(c) for c in counts if c > 0]
    k = len(positives)
    if k <= 1:
        return 0.0
    total = sum(positives)
    if total <= 0.0:
        return 0.0

    entropy = 0.0
    for c in positives:
        p = c / total
        entropy -= p * math.log2(p)
    return round(min(1.0, max(0.0, entropy / math.log2(k))), 6)


def extract_entropy_features(
    commit: ExtractedCommitRecord,
    *,
    author_historical_file_counts: dict[str, int],
) -> dict[str, Any]:
    """Compute file, directory, and strictly historical developer change entropy."""
    file_weights: list[int] = []
    dir_weights: dict[str, int] = {}

    for cf in commit.changed_files:
        churn = max(0, int(cf.additions)) + max(0, int(cf.deletions))
        weight = churn if churn > 0 else 1
        file_weights.append(weight)

        norm_path = (cf.path or "").replace("\\", "/").strip()
        if norm_path:
            parent = str(PurePosixPath(norm_path).parent)
            dir_key = "" if parent == "." else parent
            dir_weights[dir_key] = dir_weights.get(dir_key, 0) + weight

    # If commit has zero churn across >= 2 files (e.g. pure renames), uniform weights apply safely;
    # if all files have actual churn, distribute proportionally to file churn.
    total_actual_churn = sum(
        max(0, int(cf.additions)) + max(0, int(cf.deletions))
        for cf in commit.changed_files
    )
    if total_actual_churn > 0:
        churn_file_weights = [
            max(0, int(cf.additions)) + max(0, int(cf.deletions))
            for cf in commit.changed_files
        ]
        churn_dir_weights: dict[str, int] = {}
        for cf in commit.changed_files:
            churn = max(0, int(cf.additions)) + max(0, int(cf.deletions))
            norm_path = (cf.path or "").replace("\\", "/").strip()
            if norm_path and churn > 0:
                parent = str(PurePosixPath(norm_path).parent)
                dir_key = "" if parent == "." else parent
                churn_dir_weights[dir_key] = churn_dir_weights.get(dir_key, 0) + churn
        file_entropy = normalized_shannon_entropy(churn_file_weights)
        dir_entropy = normalized_shannon_entropy(list(churn_dir_weights.values()))
    else:
        file_entropy = normalized_shannon_entropy(file_weights)
        dir_entropy = normalized_shannon_entropy(list(dir_weights.values()))

    dev_entropy = normalized_shannon_entropy(list(author_historical_file_counts.values()))

    return {
        "file_change_entropy": file_entropy,
        "directory_change_entropy": dir_entropy,
        "developer_change_entropy": dev_entropy,
    }
