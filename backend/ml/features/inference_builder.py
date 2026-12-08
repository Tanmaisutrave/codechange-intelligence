"""Point-in-time single-commit feature builder for online inference without leakage."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
from typing import Any, Sequence

from app.core.security import validate_commit_sha
from ml.datasets.git_extractor import (
    ChangedFileRecord,
    ExtractedCommitRecord,
    extract_commits,
)
from ml.features.ast_features import GitBlobReader, extract_precommit_ast_features
from ml.features.commit_features import extract_commit_features
from ml.features.developer_features import (
    DeveloperHistoryTracker,
    resolve_author_identity,
)
from ml.features.entropy_features import extract_entropy_features
from ml.features.file_history_features import FileHistoryTracker
from ml.features.temporal_features import TemporalHistoryTracker


@dataclass(slots=True)
class InferenceFeatureResult:
    commit: ExtractedCommitRecord
    features: dict[str, Any]
    missing_features: list[str]
    feature_validation_status: str
    prior_commits_used: int
    future_commits_excluded: int


def extract_single_commit_record(
    repo_dir: Path, commit_sha: str, *, repository_id: str, timeout_seconds: int = 30
) -> ExtractedCommitRecord | None:
    """Extract a single commit record directly from Git when not yet indexed in JSONL."""
    clean_sha = validate_commit_sha(commit_sha, require_full_40=True)
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--verify", f"{clean_sha}^{{commit}}"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired:
        return None
    if proc.returncode != 0:
        return None
    commits = extract_commits(
        repo_dir,
        repository_id=repository_id,
        max_commits=1,
        rev_range=f"{clean_sha}^..{clean_sha}",
    )
    if commits:
        return commits[0]
    # Root commit fallback (no commit^ parent)
    commits = extract_commits(
        repo_dir,
        repository_id=repository_id,
        max_commits=1,
        rev_range=clean_sha,
    )
    for c in commits:
        if c.commit_sha == clean_sha:
            return c
    return None


def build_inference_features_for_commit(
    *,
    target_commit: ExtractedCommitRecord,
    commits_history: Sequence[ExtractedCommitRecord],
    repo_dir: Path,
    expected_feature_columns: Sequence[str],
    traces: Sequence[dict[str, Any]] = (),
    verified_fix_shas: set[str] | None = None,
) -> InferenceFeatureResult:
    """Compute exact 68 inference features using ONLY target commit, parent[0], and history < t_c.

    Strictly excludes any commit with ``author_timestamp_epoch >= target_commit.author_timestamp_epoch``,
    never uses any labels as features, and never fabricates unavailable AST/recency metrics.
    """
    t_c = int(target_commit.author_timestamp_epoch)
    target_sha = target_commit.commit_sha

    strict_prior_commits = [
        c
        for c in commits_history
        if c.commit_sha != target_sha and int(c.author_timestamp_epoch) < t_c
    ]
    future_excluded = len(commits_history) - len(strict_prior_commits) - (
        1 if any(c.commit_sha == target_sha for c in commits_history) else 0
    )

    strict_prior_commits.sort(
        key=lambda c: (int(c.author_timestamp_epoch), c.commit_sha)
    )

    # Filter trace/fix evidence strictly to fixing commits confirmed < t_c
    verified_fixes = verified_fix_shas or set()
    prior_commit_shas = {c.commit_sha for c in strict_prior_commits}
    commit_confirm_map: dict[str, int] = {}
    file_confirm_map: dict[str, dict[str, int]] = {}

    for tr in traces:
        if tr.get("szz_status") != "accepted":
            continue
        fix_ep = tr.get("fixing_commit_timestamp_epoch")
        cand_sha = tr.get("candidate_commit_sha")
        if fix_ep is None or not cand_sha or cand_sha not in prior_commit_shas:
            continue
        fix_ep_int = int(fix_ep)
        if fix_ep_int >= t_c:
            continue
        if cand_sha not in commit_confirm_map or fix_ep_int < commit_confirm_map[cand_sha]:
            commit_confirm_map[cand_sha] = fix_ep_int
        fpath = str(tr.get("file_path") or "").replace("\\", "/").strip()
        if fpath:
            fmap = file_confirm_map.setdefault(cand_sha, {})
            if fpath not in fmap or fix_ep_int < fmap[fpath]:
                fmap[fpath] = fix_ep_int

    dev_tracker = DeveloperHistoryTracker()
    file_tracker = FileHistoryTracker()
    temporal_tracker = TemporalHistoryTracker()

    # Replay history strictly < t_c cleanly in chronological timestamp batches
    batches: list[list[ExtractedCommitRecord]] = []
    for c in strict_prior_commits:
        if not batches or int(batches[-1][0].author_timestamp_epoch) != int(
            c.author_timestamp_epoch
        ):
            batches.append([c])
        else:
            batches[-1].append(c)

    for batch in batches:
        for c in batch:
            sha = c.commit_sha
            dev_tracker.commit_update(
                c,
                bug_inducing_confirm_epoch=commit_confirm_map.get(sha),
            )
            file_tracker.commit_update(
                c,
                bug_inducing_file_confirm_epochs=file_confirm_map.get(sha),
                is_verified_bug_fix=(sha in verified_fixes),
            )
            temporal_tracker.commit_update(c)

    # Now extract features for target_commit solely from state < t_c + parent_shas[0] AST
    file_hist_feats, file_contributors_union = file_tracker.extract_features(target_commit)
    author_key, _ = resolve_author_identity(target_commit)
    author_file_counts = dev_tracker.get_author_file_counts(author_key)

    with GitBlobReader(repo_dir) as blob_reader:
        ast_feats = extract_precommit_ast_features(
            target_commit, blob_reader=blob_reader
        )

    combined: dict[str, Any] = {}
    combined.update(extract_commit_features(target_commit))
    combined.update(
        dev_tracker.extract_features(
            target_commit, file_prev_authors_union_count=file_contributors_union
        )
    )
    combined.update(file_hist_feats)
    combined.update(
        extract_entropy_features(
            target_commit, author_historical_file_counts=author_file_counts
        )
    )
    combined.update(ast_feats)
    combined.update(temporal_tracker.extract_features(target_commit))

    # Validate exact schema coverage & ordering
    expected_set = set(expected_feature_columns)
    actual_set = set(combined.keys())
    if expected_set != actual_set:
        missing_cols = sorted(expected_set - actual_set)
        extra_cols = sorted(actual_set - expected_set)
        raise ValueError(
            f"Inference feature schema mismatch (missing={missing_cols}, extra={extra_cols})."
        )

    ordered_features = {col: combined[col] for col in expected_feature_columns}
    missing_features = [col for col, val in ordered_features.items() if val is None]
    status_str = (
        "valid_with_nullable_features" if missing_features else "valid"
    )

    return InferenceFeatureResult(
        commit=target_commit,
        features=ordered_features,
        missing_features=missing_features,
        feature_validation_status=status_str,
        prior_commits_used=len(strict_prior_commits),
        future_commits_excluded=max(0, future_excluded),
    )


def build_inference_feature_dataset(
    *,
    commits: Sequence[ExtractedCommitRecord],
    repo_dir: Path | None,
    expected_feature_columns: Sequence[str],
    repository_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build leakage-free 68-feature dataset for an onboarded repository (zero labels).

    Processes commits chronologically in monotonic timestamp batches so every commit c
    reads only target commit diff, parent_shas[0] pre-commit AST (when Python), and history < t_c.
    """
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

    records: list[dict[str, Any]] = []
    python_ast_commits = 0
    non_python_commits = 0
    total_churn_vals: list[int] = []
    files_changed_vals: list[int] = []
    missing_counts: list[int] = []

    def _run_with_reader(blob_reader: GitBlobReader | None) -> None:
        nonlocal python_ast_commits, non_python_commits
        for _ep, batch_commits in batches:
            for commit in batch_commits:
                file_hist_feats, file_contributors_union = file_tracker.extract_features(commit)
                author_key, _ = resolve_author_identity(commit)
                author_file_counts = dev_tracker.get_author_file_counts(author_key)

                combined: dict[str, Any] = {}
                combined.update(extract_commit_features(commit))
                combined.update(
                    dev_tracker.extract_features(
                        commit, file_prev_authors_union_count=file_contributors_union
                    )
                )
                combined.update(file_hist_feats)
                combined.update(
                    extract_entropy_features(
                        commit, author_historical_file_counts=author_file_counts
                    )
                )
                combined.update(extract_precommit_ast_features(commit, blob_reader=blob_reader))
                combined.update(temporal_tracker.extract_features(commit))

                missing_expected = [c for c in expected_feature_columns if c not in combined]
                if missing_expected:
                    raise ValueError(
                        f"Missing expected feature column(s) during batch inference build: {missing_expected}"
                    )
                ordered = {col: combined[col] for col in expected_feature_columns}
                if int(ordered.get("ast_py_files_analyzed") or 0) > 0:
                    python_ast_commits += 1
                else:
                    non_python_commits += 1

                total_churn_vals.append(int(ordered.get("total_churn") or 0))
                files_changed_vals.append(int(ordered.get("files_changed") or 0))
                missing_counts.append(sum(1 for v in ordered.values() if v is None))

                records.append(
                    {
                        "repository_id": repository_id,
                        "commit_sha": commit.commit_sha,
                        "commit_timestamp_epoch": int(commit.author_timestamp_epoch),
                        "commit_timestamp_utc": str(commit.author_timestamp_iso),
                        "timestamp_definition": "author_timestamp_epoch_utc",
                        "label": "unknown",
                        "label_confidence": "none",
                        "label_status": "inference_only",
                        "label_reason": "onboarded_inference_repository",
                        "is_proxy_negative": False,
                        "eligible_for_supervised_training": False,
                        "features": ordered,
                    }
                )

            for commit in batch_commits:
                dev_tracker.commit_update(commit, bug_inducing_confirm_epoch=None)
                file_tracker.commit_update(
                    commit,
                    bug_inducing_file_confirm_epochs=None,
                    is_verified_bug_fix=False,
                )
                temporal_tracker.commit_update(commit)

    if repo_dir is not None and repo_dir.exists():
        with GitBlobReader(repo_dir) as reader:
            _run_with_reader(reader)
    else:
        _run_with_reader(None)

    n = len(records)
    summary: dict[str, Any] = {
        "repository_id": repository_id,
        "feature_count": len(expected_feature_columns),
        "total_commits": n,
        "python_ast_supported_commits": python_ast_commits,
        "non_python_or_unparsed_commits": non_python_commits,
        "python_ast_coverage_ratio": round(python_ast_commits / n, 4) if n else 0.0,
        "avg_nullable_features_per_commit": round(sum(missing_counts) / n, 2) if n else 0.0,
        "mean_total_churn": round(sum(total_churn_vals) / n, 2) if n else 0.0,
        "max_total_churn": max(total_churn_vals, default=0),
        "mean_files_changed": round(sum(files_changed_vals) / n, 2) if n else 0.0,
        "nullable_ast_strategy": (
            "Unsupported or non-Python AST metrics remain null without fabrication "
            "and use the trained preprocessor SimpleImputer + MissingIndicator."
        ),
    }
    return records, summary
