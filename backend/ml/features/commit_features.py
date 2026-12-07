"""Commit-level structural and message feature extraction (available at commit time t_c)."""

from __future__ import annotations

from pathlib import PurePosixPath
import re
from typing import Any

from ml.datasets.git_extractor import ExtractedCommitRecord

_FIX_TOKEN_RE = re.compile(r"\b(?:fix(?:e[sd]|ing)?|bug(?:fix)?|hotfix|patch|regression)\b", re.IGNORECASE)
_FEAT_TOKEN_RE = re.compile(r"\b(?:feat(?:ure)?|add(?:s|ed|ing)?|implement(?:s|ed|ing)?)\b", re.IGNORECASE)
_REFACTOR_TOKEN_RE = re.compile(r"\b(?:refactor(?:s|ed|ing)?|cleanup|clean\s+up|typing|lint|format)\b", re.IGNORECASE)
_DOCS_TOKEN_RE = re.compile(r"\b(?:docs?|documentation|readme|typo)\b", re.IGNORECASE)
_TEST_TOKEN_RE = re.compile(r"\b(?:tests?|testing|pytest|coverage)\b", re.IGNORECASE)


def extract_commit_features(commit: ExtractedCommitRecord) -> dict[str, Any]:
    """Compute commit-level features solely from commit metadata and diff stats at t_c."""
    changed = commit.changed_files or []
    files_changed = len(changed)

    lines_added = 0
    lines_deleted = 0
    max_file_churn = 0
    files_added = 0
    files_modified = 0
    files_deleted = 0
    files_renamed = 0
    directories: set[str] = set()
    extensions: set[str] = set()

    for cf in changed:
        add = max(0, int(cf.additions))
        dele = max(0, int(cf.deletions))
        churn = add + dele
        lines_added += add
        lines_deleted += dele
        if churn > max_file_churn:
            max_file_churn = churn

        status = (cf.status or "").lower()
        if status == "added":
            files_added += 1
        elif status == "modified":
            files_modified += 1
        elif status == "deleted":
            files_deleted += 1
        elif status == "renamed":
            files_renamed += 1

        norm_path = (cf.path or "").replace("\\", "/").strip()
        if norm_path:
            posix = PurePosixPath(norm_path)
            parent_str = str(posix.parent)
            directories.add("" if parent_str == "." else parent_str)
            extensions.add(posix.suffix.lower())

    total_churn = lines_added + lines_deleted
    avg_churn_per_file = (
        round(total_churn / files_changed, 6) if files_changed > 0 else 0.0
    )

    msg = commit.message or ""
    msg_length = len(msg)
    msg_word_count = len(msg.split())
    parent_count = len(commit.parent_shas or [])

    return {
        "files_changed": files_changed,
        "lines_added": lines_added,
        "lines_deleted": lines_deleted,
        "total_churn": total_churn,
        "avg_churn_per_file": avg_churn_per_file,
        "max_file_churn": max_file_churn,
        "files_added": files_added,
        "files_modified": files_modified,
        "files_deleted": files_deleted,
        "files_renamed": files_renamed,
        "directories_affected": len(directories),
        "extensions_affected": len(extensions),
        "msg_length": msg_length,
        "msg_word_count": msg_word_count,
        "msg_has_fix_token": int(bool(_FIX_TOKEN_RE.search(msg))),
        "msg_has_feat_token": int(bool(_FEAT_TOKEN_RE.search(msg))),
        "msg_has_refactor_token": int(bool(_REFACTOR_TOKEN_RE.search(msg))),
        "msg_has_docs_token": int(bool(_DOCS_TOKEN_RE.search(msg))),
        "msg_has_test_token": int(bool(_TEST_TOKEN_RE.search(msg))),
        "is_merge_commit": int(parent_count > 1),
        "num_parents": parent_count,
    }
