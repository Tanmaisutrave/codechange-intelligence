"""Leakage-free point-in-time feature builder integrating commits, history, AST, and SZZ labels."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.features.ast_features import GitBlobReader, extract_precommit_ast_features
from ml.features.commit_features import extract_commit_features
from ml.features.developer_features import (
    DeveloperHistoryTracker,
    resolve_author_identity,
)
from ml.features.entropy_features import extract_entropy_features
from ml.features.file_history_features import FileHistoryTracker
from ml.features.temporal_features import TemporalHistoryTracker

ALL_FEATURE_GROUPS: tuple[str, ...] = (
    "commit",
    "developer",
    "file_history",
    "entropy",
    "ast",
    "temporal",
)

FEATURE_SCHEMA_DEFINITIONS: list[dict[str, Any]] = [
    # Group A: Commit-Level Features
    {"name": "files_changed", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Number of changed files in commit c."},
    {"name": "lines_added", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Total added lines across changed files in commit c."},
    {"name": "lines_deleted", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Total deleted lines across changed files in commit c."},
    {"name": "total_churn", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "lines_added + lines_deleted in commit c."},
    {"name": "avg_churn_per_file", "group": "commit", "dtype": "float", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Mean line churn per changed file (0.0 when files_changed == 0)."},
    {"name": "max_file_churn", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Maximum single-file churn in commit c."},
    {"name": "files_added", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Count of files with status 'added'."},
    {"name": "files_modified", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Count of files with status 'modified'."},
    {"name": "files_deleted", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Count of files with status 'deleted'."},
    {"name": "files_renamed", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Count of files with status 'renamed'."},
    {"name": "directories_affected", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Number of distinct parent directories touched."},
    {"name": "extensions_affected", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Number of distinct file extensions touched."},
    {"name": "msg_length", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Character length of commit message authored at t_c."},
    {"name": "msg_word_count", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Whitespace-tokenized word count of commit message."},
    {"name": "msg_has_fix_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Binary indicator for fix/bug/hotfix/patch/regression tokens in commit message."},
    {"name": "msg_has_feat_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Binary indicator for feat/feature/add/implement tokens in commit message."},
    {"name": "msg_has_refactor_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Binary indicator for refactor/cleanup/typing/lint/format tokens in commit message."},
    {"name": "msg_has_docs_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Binary indicator for docs/readme/typo tokens in commit message."},
    {"name": "msg_has_test_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "commit_message_t_c", "description": "Binary indicator for test/pytest/coverage tokens in commit message."},
    {"name": "is_merge_commit", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_dag_t_c", "description": "1 if len(parent_shas) > 1 else 0."},
    {"name": "num_parents", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "source": "git_dag_t_c", "description": "Number of Git parent commits."},
    # Group B: Developer History Features (strictly < t_c)
    {"name": "author_prev_commit_count", "group": "developer", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_history_lt_t_c", "description": "Prior commits by same author email strictly < t_c."},
    {"name": "author_prev_bug_inducing_count", "group": "developer", "dtype": "int", "nullable": False, "non_negative": True, "source": "szz_confirmed_lt_t_c", "description": "Prior author bug-inducing commits whose confirming fix commit also occurred strictly < t_c."},
    {"name": "author_prev_commits_30d", "group": "developer", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_history_lt_t_c", "description": "Prior commits by author in [t_c - 30d, t_c)."},
    {"name": "author_prev_commit_freq_per_day", "group": "developer", "dtype": "float", "nullable": False, "non_negative": True, "source": "author_history_lt_t_c", "description": "Historical commit rate per day over author tenure strictly < t_c."},
    {"name": "author_days_since_prev_commit", "group": "developer", "dtype": "float", "nullable": True, "non_negative": True, "source": "author_history_lt_t_c", "description": "Days elapsed since author's previous commit < t_c (null for first-time author)."},
    {"name": "author_prev_modified_files_count", "group": "developer", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_history_lt_t_c", "description": "Distinct file paths previously modified by author strictly < t_c."},
    {"name": "changed_files_distinct_prev_contributors", "group": "developer", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_author_union_lt_t_c", "description": "Distinct prior contributors strictly < t_c across changed files in commit c."},
    # Group C: File History Features (strictly < t_c)
    {"name": "file_prev_changes_sum", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Sum of prior commits (< t_c) touching changed files."},
    {"name": "file_prev_changes_mean", "group": "file_history", "dtype": "float", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Mean prior commit count (< t_c) across changed files."},
    {"name": "file_prev_changes_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Max prior commit count (< t_c) across changed files."},
    {"name": "file_prev_bug_inducing_sum", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "szz_confirmed_lt_t_c", "description": "Sum of prior bug-inducing edits on changed files confirmed by fixes strictly < t_c."},
    {"name": "file_prev_bug_inducing_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "szz_confirmed_lt_t_c", "description": "Max prior confirmed bug-inducing edits (< t_c) on changed files."},
    {"name": "file_days_since_last_mod_min", "group": "file_history", "dtype": "float", "nullable": True, "non_negative": True, "source": "file_history_lt_t_c", "description": "Minimum days since prior modification (< t_c) across changed files (null if all files new)."},
    {"name": "file_days_since_last_mod_mean", "group": "file_history", "dtype": "float", "nullable": True, "non_negative": True, "source": "file_history_lt_t_c", "description": "Mean days since prior modification (< t_c) across previously existing changed files (null if all files new)."},
    {"name": "file_prev_authors_mean", "group": "file_history", "dtype": "float", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Mean distinct prior author count (< t_c) per changed file."},
    {"name": "file_prev_authors_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Max distinct prior author count (< t_c) among changed files."},
    {"name": "file_hist_churn_sum", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Cumulative historical churn (< t_c) across changed files."},
    {"name": "file_hist_churn_mean", "group": "file_history", "dtype": "float", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Mean cumulative historical churn (< t_c) per changed file."},
    {"name": "file_hist_churn_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Maximum cumulative historical churn (< t_c) among changed files."},
    {"name": "file_hist_avg_churn_mean", "group": "file_history", "dtype": "float", "nullable": True, "non_negative": True, "source": "file_history_lt_t_c", "description": "Mean per-file historical average churn per change (< t_c); null when no prior file history exists."},
    {"name": "file_hist_avg_churn_max", "group": "file_history", "dtype": "float", "nullable": True, "non_negative": True, "source": "file_history_lt_t_c", "description": "Max per-file historical average churn per change (< t_c); null when no prior file history exists."},
    {"name": "file_hist_change_freq_30d_sum", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Sum of prior modifications to changed files within [t_c - 30d, t_c)."},
    {"name": "file_hist_change_freq_30d_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "file_history_lt_t_c", "description": "Max prior modifications to any single changed file within [t_c - 30d, t_c)."},
    {"name": "file_prior_bug_fix_sum", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "verified_fixes_lt_t_c", "description": "Sum of prior verified bug-fix commits (< t_c) touching the changed files."},
    {"name": "file_prior_bug_fix_max", "group": "file_history", "dtype": "int", "nullable": False, "non_negative": True, "source": "verified_fixes_lt_t_c", "description": "Max prior verified bug-fix commits (< t_c) on any changed file."},
    # Group D: Change Entropy Features
    {"name": "file_change_entropy", "group": "entropy", "dtype": "float", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Normalized Shannon entropy [0,1] of churn distribution across changed files."},
    {"name": "directory_change_entropy", "group": "entropy", "dtype": "float", "nullable": False, "non_negative": True, "source": "git_diff_commit", "description": "Normalized Shannon entropy [0,1] of churn distribution across changed directories."},
    {"name": "developer_change_entropy", "group": "entropy", "dtype": "float", "nullable": False, "non_negative": True, "source": "author_history_lt_t_c", "description": "Normalized Shannon entropy [0,1] across developer's prior file modification counts strictly < t_c."},
    # Group E: Pre-Commit Python AST Complexity Features (parent_shas[0])
    {"name": "ast_py_files_analyzed", "group": "ast", "dtype": "int", "nullable": False, "non_negative": True, "source": "parent_tree_python_ast", "description": "Number of pre-existing Python files in commit analyzed via parent-version AST."},
    {"name": "ast_unsupported_or_new_files", "group": "ast", "dtype": "int", "nullable": False, "non_negative": True, "source": "parent_tree_python_ast", "description": "Number of non-Python, binary, or new files skipped from Python AST analysis."},
    {"name": "ast_parse_errors", "group": "ast", "dtype": "int", "nullable": False, "non_negative": True, "source": "parent_tree_python_ast", "description": "Count of pre-commit Python blobs that failed ast.parse."},
    {"name": "ast_function_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total Python functions in pre-commit parent blobs (null when ast_py_files_analyzed == 0)."},
    {"name": "ast_class_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total Python classes in pre-commit parent blobs (null when ast_py_files_analyzed == 0)."},
    {"name": "ast_max_nesting_depth_max", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Max Python AST block nesting depth across pre-commit parent blobs."},
    {"name": "ast_avg_function_length_mean", "group": "ast", "dtype": "float", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Mean line length of functions across pre-commit Python blobs (null if 0 functions or 0 .py files)."},
    {"name": "ast_max_function_length_max", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Max line length of any function in pre-commit Python blobs."},
    {"name": "ast_conditional_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total If/IfExp nodes in pre-commit Python blobs."},
    {"name": "ast_loop_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total For/AsyncFor/While nodes in pre-commit Python blobs."},
    {"name": "ast_exception_handling_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total Try/ExceptHandler/Raise nodes in pre-commit Python blobs."},
    {"name": "ast_import_count_sum", "group": "ast", "dtype": "int", "nullable": True, "non_negative": True, "source": "parent_tree_python_ast", "description": "Total Import/ImportFrom nodes in pre-commit Python blobs."},
    # Group F: Temporal Features
    {"name": "commit_hour_utc", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_timestamp_utc", "description": "UTC hour of day [0..23] derived from author_timestamp_epoch."},
    {"name": "commit_day_of_week", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_timestamp_utc", "description": "UTC day of week [0=Mon..6=Sun] derived from author_timestamp_epoch."},
    {"name": "is_weekend", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "author_timestamp_utc", "description": "1 if commit_day_of_week in (5, 6) else 0."},
    {"name": "days_since_prev_repo_commit", "group": "temporal", "dtype": "float", "nullable": True, "non_negative": True, "source": "repo_history_lt_t_c", "description": "Days since preceding repository commit strictly < t_c (null for earliest commit timestamp)."},
    {"name": "repo_hist_commit_count", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "repo_history_lt_t_c", "description": "Total repository commits strictly < t_c."},
    {"name": "repo_hist_commits_7d", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "repo_history_lt_t_c", "description": "Repository commits in [t_c - 7d, t_c)."},
    {"name": "repo_hist_commits_30d", "group": "temporal", "dtype": "int", "nullable": False, "non_negative": True, "source": "repo_history_lt_t_c", "description": "Repository commits in [t_c - 30d, t_c)."},
]


def get_schema_for_groups(enabled_groups: Sequence[str] | None = None) -> list[dict[str, Any]]:
    groups = set(enabled_groups or ALL_FEATURE_GROUPS)
    return [dict(item) for item in FEATURE_SCHEMA_DEFINITIONS if item["group"] in groups]


def _compute_point_in_time_defect_confirmations(
    traces: Sequence[dict[str, Any]],
) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    """Return earliest accepted fixing timestamp per candidate SHA and per (candidate, file).

    Used strictly to ensure that a historical commit only counts as a *known* bug-inducing
    commit at prediction time ``t_c`` once ``earliest_fix_timestamp < t_c``.
    """
    commit_earliest_fix: dict[str, int] = {}
    file_earliest_fix: dict[str, dict[str, int]] = defaultdict(dict)

    for tr in traces:
        if tr.get("szz_status") != "accepted":
            continue
        cand_sha = tr.get("candidate_commit_sha")
        fix_ep = tr.get("fixing_commit_timestamp_epoch")
        fpath = str(tr.get("file_path") or "").replace("\\", "/").strip()
        if not cand_sha or fix_ep is None:
            continue
        fix_ep_int = int(fix_ep)

        if cand_sha not in commit_earliest_fix or fix_ep_int < commit_earliest_fix[cand_sha]:
            commit_earliest_fix[cand_sha] = fix_ep_int

        if fpath:
            cur = file_earliest_fix[cand_sha].get(fpath)
            if cur is None or fix_ep_int < cur:
                file_earliest_fix[cand_sha][fpath] = fix_ep_int

    return commit_earliest_fix, file_earliest_fix


def build_commit_feature_dataset(
    *,
    commits: Sequence[ExtractedCommitRecord],
    labels_by_sha: dict[str, dict[str, Any]],
    repo_dir: Path | None = None,
    traces: Sequence[dict[str, Any]] = (),
    verified_fix_shas: set[str] | None = None,
    enabled_groups: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build leakage-free point-in-time feature records ordered ascending chronologically.

    Returns ``(feature_records, schema_definitions)``.
    """
    groups = set(enabled_groups or ALL_FEATURE_GROUPS)
    unknown_groups = groups - set(ALL_FEATURE_GROUPS)
    if unknown_groups:
        raise ValueError(f"Unsupported feature groups: {sorted(unknown_groups)}")

    schema_defs = get_schema_for_groups(sorted(groups))
    verified_fixes = verified_fix_shas or set()
    commit_confirm_map, file_confirm_map = _compute_point_in_time_defect_confirmations(traces)

    # Sort ascending by author_timestamp_epoch (oldest -> newest) deterministically.
    # Input index tie-breaker preserves deterministic order for same-timestamp commits,
    # while batching by timestamp T prevents same-T information from leaking horizontally.
    indexed_sorted = sorted(
        enumerate(commits),
        key=lambda pair: (int(pair[1].author_timestamp_epoch), -pair[0], pair[1].commit_sha),
    )

    # Group into monotonic timestamp batches so all commits sharing timestamp T read history < T.
    batches: list[tuple[int, list[ExtractedCommitRecord]]] = []
    for _idx, commit in indexed_sorted:
        ep = int(commit.author_timestamp_epoch)
        if not batches or batches[-1][0] != ep:
            batches.append((ep, [commit]))
        else:
            batches[-1][1].append(commit)

    dev_tracker = DeveloperHistoryTracker()
    file_tracker = FileHistoryTracker()
    temporal_tracker = TemporalHistoryTracker()

    feature_records: list[dict[str, Any]] = []

    def _run_with_reader(blob_reader: GitBlobReader | None) -> None:
        for _batch_epoch, batch_commits in batches:
            # Phase 1: Extract features for ALL commits at timestamp T using frozen state < T.
            for commit in batch_commits:
                sha = commit.commit_sha
                label_row = labels_by_sha.get(sha)
                if label_row is None:
                    raise KeyError(
                        f"Missing SZZ label record for commit_sha={sha}; cannot silently drop or invent label."
                    )

                file_hist_feats, file_contributors_union = file_tracker.extract_features(
                    commit
                )
                author_key, _ = resolve_author_identity(commit)
                author_file_counts = dev_tracker.get_author_file_counts(author_key)

                feature_dict: dict[str, Any] = {}
                if "commit" in groups:
                    feature_dict.update(extract_commit_features(commit))
                if "developer" in groups:
                    feature_dict.update(
                        dev_tracker.extract_features(
                            commit,
                            file_prev_authors_union_count=file_contributors_union,
                        )
                    )
                if "file_history" in groups:
                    feature_dict.update(file_hist_feats)
                if "entropy" in groups:
                    feature_dict.update(
                        extract_entropy_features(
                            commit,
                            author_historical_file_counts=author_file_counts,
                        )
                    )
                if "ast" in groups:
                    feature_dict.update(
                        extract_precommit_ast_features(
                            commit,
                            blob_reader=blob_reader,
                        )
                    )
                if "temporal" in groups:
                    feature_dict.update(temporal_tracker.extract_features(commit))

                label_val = label_row["label"]
                feature_records.append(
                    {
                        "repository_id": str(label_row.get("repository_id") or commit.repository_id),
                        "commit_sha": sha,
                        "commit_timestamp_epoch": int(commit.author_timestamp_epoch),
                        "commit_timestamp_utc": str(commit.author_timestamp_iso),
                        "timestamp_definition": "author_timestamp_epoch_utc",
                        "label": label_val,
                        "label_confidence": str(label_row.get("confidence", "none")),
                        "label_status": str(label_row.get("label_status", "")),
                        "label_reason": str(label_row.get("reason", "")),
                        "is_proxy_negative": bool(label_val == 0),
                        "eligible_for_supervised_training": bool(label_val in (0, 1)),
                        "observation_end_date": str(label_row.get("observation_end_utc", "")),
                        "features": feature_dict,
                    }
                )

            # Phase 2: Commit history updates for timestamp T AFTER all T extractions finished.
            for commit in batch_commits:
                sha = commit.commit_sha
                dev_tracker.commit_update(
                    commit,
                    bug_inducing_confirm_epoch=commit_confirm_map.get(sha),
                )
                file_tracker.commit_update(
                    commit,
                    bug_inducing_file_confirm_epochs=file_confirm_map.get(sha),
                    is_verified_bug_fix=(sha in verified_fixes),
                )
                temporal_tracker.commit_update(commit)

    if "ast" in groups and repo_dir is not None and repo_dir.exists():
        with GitBlobReader(repo_dir) as reader:
            _run_with_reader(reader)
    else:
        _run_with_reader(None)

    return feature_records, schema_defs
