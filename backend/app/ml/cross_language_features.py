"""Versioned cross-language experimental feature engineering and schema registry."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path, PurePosixPath
import re
from typing import Any, Sequence

from app.ml.diff_hunk_extractor import (
    CommitDiffHunkStats,
    extract_diff_hunk_stats_for_repo,
)
from app.ml.language_detection import analyze_commit_languages
from app.ml.language_parsers import ParserRegistry
from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.features.ast_features import GitBlobReader
from ml.features.developer_features import (
    DeveloperHistoryTracker,
    resolve_author_identity,
)
from ml.features.entropy_features import normalized_shannon_entropy
from ml.features.feature_builder import (
    FEATURE_SCHEMA_DEFINITIONS as BASELINE_68_SCHEMA_DEFINITIONS,
    _compute_point_in_time_defect_confirmations,
)
from ml.features.file_history_features import FileHistoryTracker
from ml.features.temporal_features import TemporalHistoryTracker

SCHEMA_SET_A_ID = "baseline_v1_68"
SCHEMA_SET_B_ID = "lang_agnostic_v1"
SCHEMA_SET_C_ID = "lang_aware_v1"

_FIX_TOKEN_RE = re.compile(
    r"\b(?:fix(?:e[sd]|ing)?|bug(?:fix)?|hotfix|patch|regression)\b", re.IGNORECASE
)
_FEAT_TOKEN_RE = re.compile(
    r"\b(?:feat(?:ure)?|add(?:s|ed|ing)?|implement(?:s|ed|ing)?)\b", re.IGNORECASE
)
_REFACTOR_TOKEN_RE = re.compile(
    r"\b(?:refactor(?:s|ed|ing)?|cleanup|clean\s+up|typing|lint|format)\b", re.IGNORECASE
)
_DOCS_TOKEN_RE = re.compile(
    r"\b(?:docs?|documentation|readme|typo)\b", re.IGNORECASE
)
# Language-neutral test token matcher (does not privilege Python's pytest)
_NEUTRAL_TEST_TOKEN_RE = re.compile(
    r"\b(?:tests?|testing|spec|specs|coverage|assert|vitest|jest|junit|pytest|unittest)\b",
    re.IGNORECASE,
)

PARSER_AVAILABILITY_FLAGS: frozenset[str] = frozenset(
    {
        "struct_parsed_files_count",
        "struct_parse_errors",
        "struct_parser_unavailable_files",
        "struct_unsupported_or_new_files",
        "struct_parser_available_ratio",
        "struct_coverage_ratio",
        "struct_parse_success_ratio",
    }
)

LANG_AGNOSTIC_SCHEMA_DEFINITIONS: list[dict[str, Any]] = [
    # Group 1: Commit Characteristics (language-agnostic)
    {"name": "files_changed", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Number of changed files in commit."},
    {"name": "lines_added", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Total lines added across changed files."},
    {"name": "lines_deleted", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Total lines deleted across changed files."},
    {"name": "total_churn", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "lines_added + lines_deleted."},
    {"name": "avg_churn_per_file", "group": "commit", "dtype": "float", "nullable": False, "non_negative": True, "description": "Mean line churn per changed file."},
    {"name": "max_file_churn", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Max line churn in a single changed file."},
    {"name": "files_added", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of newly added files."},
    {"name": "files_modified", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of modified files."},
    {"name": "files_deleted", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of deleted files."},
    {"name": "files_renamed", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of renamed files."},
    {"name": "binary_file_count", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of binary files excluded from structural parsing."},
    {"name": "directories_affected", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of distinct parent directories touched."},
    {"name": "extensions_affected", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of distinct file extensions touched."},
    {"name": "is_merge_commit", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "1 if len(parent_shas) > 1 else 0."},
    {"name": "num_parents", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Number of Git parent commits."},
    {"name": "msg_length", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Character length of commit message."},
    {"name": "msg_word_count", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Word count of commit message."},
    {"name": "msg_has_fix_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Fix/bug/patch keyword indicator in commit message."},
    {"name": "msg_has_feat_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Feature/add/implement keyword indicator."},
    {"name": "msg_has_refactor_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Refactor/cleanup/lint keyword indicator."},
    {"name": "msg_has_docs_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Docs/readme/typo keyword indicator."},
    {"name": "msg_has_test_token", "group": "commit", "dtype": "int", "nullable": False, "non_negative": True, "description": "Language-neutral test/spec/coverage keyword indicator."},
    # Group 2: Diff Characteristics
    {"name": "changed_line_ratio", "group": "diff", "dtype": "float", "nullable": True, "non_negative": True, "description": "min(50.0, total_churn / precommit_text_loc); null if 0 pre-commit text lines."},
    {"name": "added_deleted_ratio", "group": "diff", "dtype": "float", "nullable": False, "non_negative": True, "description": "min(100.0, lines_added / max(1, lines_deleted))."},
    {"name": "diff_hunk_count", "group": "diff", "dtype": "int", "nullable": False, "non_negative": True, "description": "Number of diff hunks across the commit patch."},
    {"name": "avg_diff_hunk_size", "group": "diff", "dtype": "float", "nullable": False, "non_negative": True, "description": "Mean changed lines (old+new) per diff hunk."},
    {"name": "max_diff_hunk_size", "group": "diff", "dtype": "int", "nullable": False, "non_negative": True, "description": "Max changed lines within a single diff hunk."},
    {"name": "files_large_change_count", "group": "diff", "dtype": "int", "nullable": False, "non_negative": True, "description": "Number of changed files with churn >= 100 lines."},
    {"name": "files_large_deletion_count", "group": "diff", "dtype": "int", "nullable": False, "non_negative": True, "description": "Number of changed files with deletions >= 50 lines."},
    # Group 3: Change Distribution & Language-Agnostic Composition
    {"name": "file_change_entropy", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Normalized Shannon entropy across changed file churn."},
    {"name": "directory_change_entropy", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Normalized Shannon entropy across changed directory churn."},
    {"name": "file_type_entropy", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Normalized Shannon entropy across file extensions."},
    {"name": "language_entropy", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Normalized Shannon entropy across detected languages."},
    {"name": "developer_change_entropy", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Normalized Shannon entropy across author prior edited files (< t_c)."},
    {"name": "file_churn_concentration", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "HHI concentration index across changed file churn shares [0,1]."},
    {"name": "directory_churn_concentration", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "HHI concentration index across changed directory churn shares [0,1]."},
    {"name": "max_file_churn_share", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Maximum single-file share of total commit churn [0,1]."},
    {"name": "source_code_file_ratio", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Share of non-binary changed files classified as source code."},
    {"name": "docs_config_file_ratio", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Share of non-binary changed files classified as docs/config/markup."},
    {"name": "unknown_language_file_ratio", "group": "distribution", "dtype": "float", "nullable": False, "non_negative": True, "description": "Share of non-binary changed files with unrecognized/unknown language."},
    {"name": "is_mixed_language", "group": "distribution", "dtype": "int", "nullable": False, "non_negative": True, "description": "1 if commit spans >1 distinct named languages else 0."},
    # Group 4: Historical Developer, File & Temporal Features (< t_c strictly)
    *[
        dict(entry)
        for entry in BASELINE_68_SCHEMA_DEFINITIONS
        if entry["group"] in {"developer", "file_history", "temporal"}
    ],
]

LANG_AWARE_EXTRA_DEFINITIONS: list[dict[str, Any]] = [
    {"name": "struct_parsed_files_count", "group": "structural_meta", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of pre-commit source files successfully parsed across supported languages."},
    {"name": "struct_parse_errors", "group": "structural_meta", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of pre-commit source files that failed structural parsing."},
    {"name": "struct_parser_unavailable_files", "group": "structural_meta", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of changed source files whose language parser runtime was unavailable."},
    {"name": "struct_unsupported_or_new_files", "group": "structural_meta", "dtype": "int", "nullable": False, "non_negative": True, "description": "Count of new, binary, or non-source files skipped by structural parsers."},
    {"name": "struct_parser_available_ratio", "group": "structural_meta", "dtype": "float", "nullable": False, "non_negative": True, "description": "Share of changed source files with an available language parser."},
    {"name": "struct_coverage_ratio", "group": "structural_meta", "dtype": "float", "nullable": False, "non_negative": True, "description": "Share of changed files covered by valid structural parsing."},
    {"name": "struct_parse_success_ratio", "group": "structural_meta", "dtype": "float", "nullable": True, "non_negative": True, "description": "Successful parses / attempted parses; null when 0 files attempted."},
    {"name": "struct_precommit_loc_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Sum of non-empty LOC in parsed pre-commit blobs (null if 0 parsed)."},
    {"name": "struct_function_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Sum of functions/methods across parsed pre-commit blobs."},
    {"name": "struct_class_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Sum of classes across parsed pre-commit blobs."},
    {"name": "struct_max_nesting_depth_max", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Maximum structural nesting depth across parsed pre-commit blobs."},
    {"name": "struct_avg_function_length_mean", "group": "structural", "dtype": "float", "nullable": True, "non_negative": True, "description": "Mean function length (lines) across parsed pre-commit functions."},
    {"name": "struct_max_function_length_max", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Max function length (lines) across parsed pre-commit functions."},
    {"name": "struct_conditional_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Total branching conditionals (if/ternary/switch/match) across parsed blobs."},
    {"name": "struct_loop_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Total loop statements across parsed blobs."},
    {"name": "struct_exception_handling_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Total try/catch/except/throw/raise nodes across parsed blobs."},
    {"name": "struct_import_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Total module/import statements across parsed blobs."},
    {"name": "struct_return_count_sum", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Total return/yield nodes across parsed blobs."},
    {"name": "struct_cyclomatic_complexity_max", "group": "structural", "dtype": "int", "nullable": True, "non_negative": True, "description": "Max cyclomatic complexity proxy across parsed pre-commit blobs."},
    {"name": "struct_cyclomatic_complexity_mean", "group": "structural", "dtype": "float", "nullable": True, "non_negative": True, "description": "Mean cyclomatic complexity proxy across parsed pre-commit blobs."},
]

LANG_AWARE_SCHEMA_DEFINITIONS: list[dict[str, Any]] = [
    *LANG_AGNOSTIC_SCHEMA_DEFINITIONS,
    *LANG_AWARE_EXTRA_DEFINITIONS,
]

SCHEMA_REGISTRY: dict[str, list[dict[str, Any]]] = {
    SCHEMA_SET_A_ID: list(BASELINE_68_SCHEMA_DEFINITIONS),
    SCHEMA_SET_B_ID: list(LANG_AGNOSTIC_SCHEMA_DEFINITIONS),
    SCHEMA_SET_C_ID: list(LANG_AWARE_SCHEMA_DEFINITIONS),
}


def get_experimental_schema_columns(schema_id: str) -> list[str]:
    if schema_id not in SCHEMA_REGISTRY:
        raise KeyError(f"Unknown experimental feature schema '{schema_id}'.")
    return [d["name"] for d in SCHEMA_REGISTRY[schema_id]]


def _hhi_concentration(weights: Sequence[int | float]) -> float:
    positives = [float(w) for w in weights if w > 0]
    total = sum(positives)
    if total <= 0.0:
        return 0.0
    return round(min(1.0, max(0.0, sum((w / total) ** 2 for w in positives))), 6)


def _compute_precommit_text_loc(
    commit: ExtractedCommitRecord,
    *,
    blob_reader: GitBlobReader | None,
) -> int:
    if blob_reader is None or not commit.parent_shas:
        return 0
    parent_sha = commit.parent_shas[0]
    total_loc = 0
    for cf in commit.changed_files:
        if cf.is_binary or cf.status == "added":
            continue
        eff = (
            cf.previous_path.replace("\\", "/").strip()
            if (cf.status == "renamed" and cf.previous_path)
            else (cf.path or "").replace("\\", "/").strip()
        )
        txt = blob_reader.read_blob_text(parent_sha, eff)
        if txt:
            total_loc += sum(1 for ln in txt.splitlines() if ln.strip())
    return total_loc


def extract_cross_language_single_commit_features(
    *,
    commit: ExtractedCommitRecord,
    hunk_stats: CommitDiffHunkStats,
    dev_tracker: DeveloperHistoryTracker,
    file_tracker: FileHistoryTracker,
    temporal_tracker: TemporalHistoryTracker,
    blob_reader: GitBlobReader | None,
    parser_registry: ParserRegistry | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compute aligned language-agnostic + language-aware features for a commit < t_c."""
    changed = commit.changed_files or []
    files_changed = len(changed)

    lines_added = 0
    lines_deleted = 0
    max_file_churn = 0
    files_added = 0
    files_modified = 0
    files_deleted = 0
    files_renamed = 0
    files_large_change = 0
    files_large_deletion = 0
    directories: set[str] = set()
    ext_weights: dict[str, int] = defaultdict(int)
    file_weights: list[int] = []
    dir_weights: dict[str, int] = defaultdict(int)

    for cf in changed:
        add = max(0, int(cf.additions))
        dele = max(0, int(cf.deletions))
        churn = add + dele
        lines_added += add
        lines_deleted += dele
        if churn > max_file_churn:
            max_file_churn = churn
        if churn >= 100:
            files_large_change += 1
        if dele >= 50:
            files_large_deletion += 1

        st = (cf.status or "").lower()
        if st == "added":
            files_added += 1
        elif st == "modified":
            files_modified += 1
        elif st == "deleted":
            files_deleted += 1
        elif st == "renamed":
            files_renamed += 1

        weight = churn if churn > 0 else 1
        file_weights.append(weight)
        norm_path = (cf.path or "").replace("\\", "/").strip()
        if norm_path:
            posix = PurePosixPath(norm_path)
            parent_str = str(posix.parent)
            dir_key = "" if parent_str == "." else parent_str
            directories.add(dir_key)
            dir_weights[dir_key] += weight
            ext_key = posix.suffix.lower() or "<none>"
            ext_weights[ext_key] += weight

    total_churn = lines_added + lines_deleted
    avg_churn_per_file = round(total_churn / files_changed, 6) if files_changed > 0 else 0.0
    max_file_churn_share = (
        round(max_file_churn / total_churn, 6)
        if total_churn > 0
        else (round(1.0 / files_changed, 6) if files_changed > 0 else 0.0)
    )

    msg = commit.message or ""
    parent_count = len(commit.parent_shas or [])
    lang_summary = analyze_commit_languages(changed, use_precommit_path_for_rename=False)
    precommit_loc = _compute_precommit_text_loc(commit, blob_reader=blob_reader)
    changed_line_ratio = (
        round(min(50.0, total_churn / precommit_loc), 6)
        if precommit_loc > 0
        else None
    )
    added_deleted_ratio = round(min(100.0, lines_added / max(1, lines_deleted)), 6)

    non_bin = lang_summary.non_binary_file_count
    src_ratio = round(lang_summary.source_code_file_count / non_bin, 6) if non_bin > 0 else 0.0
    docs_ratio = round(lang_summary.docs_config_file_count / non_bin, 6) if non_bin > 0 else 0.0
    unk_ratio = round(lang_summary.unknown_file_count / non_bin, 6) if non_bin > 0 else 0.0

    # Strict < t_c history
    file_hist_feats, file_contributors_union = file_tracker.extract_features(commit)
    author_key, _ = resolve_author_identity(commit)
    dev_feats = dev_tracker.extract_features(
        commit, file_prev_authors_union_count=file_contributors_union
    )
    author_file_counts = dev_tracker.get_author_file_counts(author_key)
    temporal_feats = temporal_tracker.extract_features(commit)

    raw_file_churns = [max(0, int(cf.additions)) + max(0, int(cf.deletions)) for cf in changed]
    if total_churn > 0:
        churn_dirs: dict[str, int] = defaultdict(int)
        for cf in changed:
            ch = max(0, int(cf.additions)) + max(0, int(cf.deletions))
            np_str = (cf.path or "").replace("\\", "/").strip()
            if ch > 0 and np_str:
                p_str = str(PurePosixPath(np_str).parent)
                churn_dirs["" if p_str == "." else p_str] += ch
        file_ent = normalized_shannon_entropy(raw_file_churns)
        dir_ent = normalized_shannon_entropy(list(churn_dirs.values()))
        file_conc = _hhi_concentration(raw_file_churns)
        dir_conc = _hhi_concentration(list(churn_dirs.values()))
    else:
        file_ent = normalized_shannon_entropy(file_weights)
        dir_ent = normalized_shannon_entropy(list(dir_weights.values()))
        file_conc = _hhi_concentration(file_weights)
        dir_conc = _hhi_concentration(list(dir_weights.values()))

    ext_ent = normalized_shannon_entropy(list(ext_weights.values()))
    dev_ent = normalized_shannon_entropy(list(author_file_counts.values()))

    if parser_registry is not None:
        struct_feats = parser_registry.extract_commit_structural_features(
            commit, blob_reader=blob_reader
        )
    else:
        struct_feats = {
            "struct_parsed_files_count": 0,
            "struct_parse_errors": 0,
            "struct_parser_unavailable_files": 0,
            "struct_unsupported_or_new_files": files_changed,
            "struct_parser_available_ratio": 0.0,
            "struct_coverage_ratio": 0.0,
            "struct_parse_success_ratio": None,
            "struct_precommit_loc_sum": None,
            "struct_function_count_sum": None,
            "struct_class_count_sum": None,
            "struct_max_nesting_depth_max": None,
            "struct_avg_function_length_mean": None,
            "struct_max_function_length_max": None,
            "struct_conditional_count_sum": None,
            "struct_loop_count_sum": None,
            "struct_exception_handling_count_sum": None,
            "struct_import_count_sum": None,
            "struct_return_count_sum": None,
            "struct_cyclomatic_complexity_max": None,
            "struct_cyclomatic_complexity_mean": None,
        }

    merged: dict[str, Any] = {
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
        "binary_file_count": lang_summary.binary_file_count,
        "directories_affected": len(directories),
        "extensions_affected": len({k for k in ext_weights if k != "<none>"}),
        "is_merge_commit": int(parent_count > 1),
        "num_parents": parent_count,
        "msg_length": len(msg),
        "msg_word_count": len(msg.split()),
        "msg_has_fix_token": int(bool(_FIX_TOKEN_RE.search(msg))),
        "msg_has_feat_token": int(bool(_FEAT_TOKEN_RE.search(msg))),
        "msg_has_refactor_token": int(bool(_REFACTOR_TOKEN_RE.search(msg))),
        "msg_has_docs_token": int(bool(_DOCS_TOKEN_RE.search(msg))),
        "msg_has_test_token": int(bool(_NEUTRAL_TEST_TOKEN_RE.search(msg))),
        "changed_line_ratio": changed_line_ratio,
        "added_deleted_ratio": added_deleted_ratio,
        "diff_hunk_count": hunk_stats.diff_hunk_count,
        "avg_diff_hunk_size": hunk_stats.avg_diff_hunk_size,
        "max_diff_hunk_size": hunk_stats.max_diff_hunk_size,
        "files_large_change_count": files_large_change,
        "files_large_deletion_count": files_large_deletion,
        "file_change_entropy": file_ent,
        "directory_change_entropy": dir_ent,
        "file_type_entropy": ext_ent,
        "language_entropy": lang_summary.language_entropy,
        "developer_change_entropy": dev_ent,
        "file_churn_concentration": file_conc,
        "directory_churn_concentration": dir_conc,
        "max_file_churn_share": max_file_churn_share,
        "source_code_file_ratio": src_ratio,
        "docs_config_file_ratio": docs_ratio,
        "unknown_language_file_ratio": unk_ratio,
        "is_mixed_language": int(lang_summary.is_mixed_language),
        **dev_feats,
        **file_hist_feats,
        **temporal_feats,
        **struct_feats,
    }

    expected_cols = get_experimental_schema_columns(SCHEMA_SET_C_ID)
    ordered = {col: merged.get(col) for col in expected_cols}
    lang_meta = {
        "primary_language": lang_summary.primary_language,
        "primary_source_language": lang_summary.primary_source_language,
        "counts_by_language": lang_summary.counts_by_language,
        "is_mixed_language": lang_summary.is_mixed_language,
    }
    return ordered, lang_meta


def build_cross_language_feature_dataset(
    *,
    commits: Sequence[ExtractedCommitRecord],
    labels_by_sha: dict[str, dict[str, Any]],
    repo_dir: Path | None = None,
    traces: Sequence[dict[str, Any]] = (),
    verified_fix_shas: set[str] | None = None,
    hunk_stats_by_sha: dict[str, CommitDiffHunkStats] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build point-in-time Phase 8.12 cross-language records ordered ascending chronologically."""
    verified_fixes = verified_fix_shas or set()
    commit_confirm_map, file_confirm_map = _compute_point_in_time_defect_confirmations(traces)

    if hunk_stats_by_sha is None and repo_dir is not None and (repo_dir / ".git").exists():
        hunk_stats_by_sha = extract_diff_hunk_stats_for_repo(repo_dir)
    hunk_map = hunk_stats_by_sha or {}

    indexed_sorted = sorted(
        enumerate(commits),
        key=lambda pair: (int(pair[1].author_timestamp_epoch), -pair[0], pair[1].commit_sha),
    )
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

    def _process(
        blob_reader: GitBlobReader | None,
        parser_registry: ParserRegistry | None,
    ) -> None:
        for _ep, batch_commits in batches:
            # Phase 1: extract features using frozen state strictly < _ep
            for commit in batch_commits:
                sha = commit.commit_sha
                label_row = labels_by_sha.get(sha)
                if label_row is None:
                    raise KeyError(f"Missing SZZ label record for commit_sha={sha}.")
                h_stats = hunk_map.get(
                    sha,
                    CommitDiffHunkStats(
                        commit_sha=sha,
                        diff_hunk_count=0,
                        avg_diff_hunk_size=0.0,
                        max_diff_hunk_size=0,
                    ),
                )
                ordered_feats, lang_meta = extract_cross_language_single_commit_features(
                    commit=commit,
                    hunk_stats=h_stats,
                    dev_tracker=dev_tracker,
                    file_tracker=file_tracker,
                    temporal_tracker=temporal_tracker,
                    blob_reader=blob_reader,
                    parser_registry=parser_registry,
                )
                feature_records.append(
                    {
                        "repository_id": commit.repository_id,
                        "commit_sha": sha,
                        "commit_timestamp_epoch": int(commit.author_timestamp_epoch),
                        "commit_timestamp_utc": commit.author_timestamp_iso,
                        "timestamp_definition": "author_timestamp_epoch",
                        "schema_version": SCHEMA_SET_C_ID,
                        "primary_language": lang_meta["primary_language"],
                        "primary_source_language": lang_meta["primary_source_language"],
                        "language_counts": lang_meta["counts_by_language"],
                        "label": label_row["label"],
                        "label_confidence": label_row.get(
                            "label_confidence", label_row.get("confidence", "none")
                        ),
                        "label_status": label_row.get("label_status", "unknown"),
                        "eligible_for_supervised_training": bool(
                            label_row.get("eligible_for_supervised_training", label_row["label"] in (0, 1))
                        ),
                        "observation_end_date": label_row.get("observation_end_date"),
                        "features": ordered_feats,
                    }
                )

            # Phase 2: commit updates to trackers after entire timestamp batch T finishes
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

    if repo_dir is not None and (repo_dir / ".git").exists():
        with GitBlobReader(repo_dir) as reader, ParserRegistry() as preg:
            _process(reader, preg)
    else:
        _process(None, None)

    return feature_records, list(LANG_AWARE_SCHEMA_DEFINITIONS)


def validate_cross_language_records(
    records: Sequence[dict[str, Any]],
    *,
    schema_id: str = SCHEMA_SET_C_ID,
) -> dict[str, Any]:
    """Validate schema order, data types, bounds, nullability, and zero invalid numbers."""
    schema_defs = SCHEMA_REGISTRY[schema_id]
    expected_cols = [d["name"] for d in schema_defs]
    col_defs = {d["name"]: d for d in schema_defs}

    errors: list[str] = []
    seen_shas: set[str] = set()
    prev_epoch = -1

    for rec in records:
        sha = str(rec.get("commit_sha") or "")
        if sha in seen_shas:
            errors.append(f"Duplicate commit_sha '{sha}'")
        seen_shas.add(sha)

        ep = int(rec.get("commit_timestamp_epoch", 0))
        if ep < prev_epoch:
            errors.append(f"Non-monotonic timestamp at {sha}: {ep} < {prev_epoch}")
        prev_epoch = ep

        feats = rec.get("features") or {}
        if list(feats.keys()) != expected_cols:
            errors.append(f"Column ordering mismatch for commit '{sha}'")
            break

        for col in expected_cols:
            cdef = col_defs[col]
            val = feats.get(col)
            if val is None:
                if not cdef.get("nullable", False):
                    errors.append(f"Non-nullable feature '{col}' is None in {sha}")
                    break
                continue
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                errors.append(f"Feature '{col}' has non-numeric value {val!r} in {sha}")
                break
            import math

            if not math.isfinite(float(val)):
                errors.append(f"Feature '{col}' is NaN/Inf in {sha}")
                break
            if cdef.get("non_negative", False) and float(val) < 0.0:
                errors.append(f"Negative value for '{col}': {val} in {sha}")
                break

    return {
        "passed": len(errors) == 0,
        "schema_version": schema_id,
        "feature_count": len(expected_cols),
        "record_count": len(records),
        "error_count": len(errors),
        "errors": errors[:20],
    }
