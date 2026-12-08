"""Validation and leakage audit for Phase 8.5 engineered commit feature datasets."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import math
import re
from typing import Any, Sequence

from ml.datasets.git_extractor import ExtractedCommitRecord

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_VALID_LABELS = (1, 0, "unknown")
_AST_METRIC_KEYS = (
    "ast_function_count_sum",
    "ast_class_count_sum",
    "ast_max_nesting_depth_max",
    "ast_avg_function_length_mean",
    "ast_max_function_length_max",
    "ast_conditional_count_sum",
    "ast_loop_count_sum",
    "ast_exception_handling_count_sum",
    "ast_import_count_sum",
)


@dataclass(slots=True)
class FeatureValidationFinding:
    severity: str
    code: str
    message: str
    commit_sha: str | None = None
    feature_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class FeatureQualitySummary:
    repository_id: str
    validated_at_utc: str
    passed: bool
    leakage_checks_passed: bool
    total_input_commits: int
    total_feature_records: int
    unique_commit_shas: int
    positive_count: int
    proxy_negative_count: int
    unknown_count: int
    supervised_training_eligible_count: int
    feature_count: int
    invalid_value_count: int
    error_count: int
    warning_count: int
    missing_value_stats: dict[str, dict[str, Any]]
    feature_ranges: dict[str, dict[str, Any]]
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_feature_dataset(
    *,
    repository_id: str,
    records: Sequence[dict[str, Any]],
    schema_defs: Sequence[dict[str, Any]],
    expected_commit_count: int | None = None,
    commits: Sequence[ExtractedCommitRecord] | None = None,
    earliest_fix_confirm_epoch: int | None = None,
    earliest_verified_fix_epoch: int | None = None,
) -> FeatureQualitySummary:
    """Validate completeness, types, ranges, label integration, AST guards, and zero leakage."""
    errors: list[FeatureValidationFinding] = []
    warnings: list[FeatureValidationFinding] = []

    expected_keys = [d["name"] for d in schema_defs]
    schema_by_name = {d["name"]: d for d in schema_defs}
    seen_shas: set[str] = set()

    pos_count = 0
    neg_count = 0
    unk_count = 0
    invalid_val_count = 0
    leakage_failed = False

    missing_counts: dict[str, int] = {k: 0 for k in expected_keys}
    numeric_values: dict[str, list[float]] = {k: [] for k in expected_keys}

    if expected_commit_count is not None and len(records) != expected_commit_count:
        errors.append(
            FeatureValidationFinding(
                "error",
                "unexpected_record_count",
                f"Expected {expected_commit_count} feature records, found {len(records)}.",
            )
        )

    prev_epoch: int | None = None
    min_epoch = min((int(r["commit_timestamp_epoch"]) for r in records), default=None)
    prior_commits_count_by_epoch: dict[int, int] = {}
    if records:
        running = 0
        epoch_groups: dict[int, int] = {}
        for r in records:
            ep = int(r["commit_timestamp_epoch"])
            epoch_groups[ep] = epoch_groups.get(ep, 0) + 1
        for ep in sorted(epoch_groups):
            prior_commits_count_by_epoch[ep] = running
            running += epoch_groups[ep]

    for rec in records:
        sha = str(rec.get("commit_sha") or "")
        if not _SHA40_RE.match(sha):
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "invalid_commit_sha",
                    f"Invalid commit_sha '{sha}'.",
                    sha,
                )
            )
        if sha in seen_shas:
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "duplicate_commit_sha",
                    f"Duplicate feature record for commit {sha}.",
                    sha,
                )
            )
        seen_shas.add(sha)

        ep = rec.get("commit_timestamp_epoch")
        if not isinstance(ep, int) or ep <= 0:
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "invalid_timestamp",
                    f"Invalid commit_timestamp_epoch '{ep}'.",
                    sha,
                )
            )
        else:
            if prev_epoch is not None and ep < prev_epoch:
                leakage_failed = True
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "incorrect_commit_ordering",
                        f"Chronological order violated: {ep} < {prev_epoch}.",
                        sha,
                    )
                )
            prev_epoch = ep

        lbl = rec.get("label")
        if lbl not in _VALID_LABELS:
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "missing_or_invalid_label",
                    f"Invalid label '{lbl}'.",
                    sha,
                )
            )
        else:
            if lbl == 1:
                pos_count += 1
            elif lbl == 0:
                neg_count += 1
            else:
                unk_count += 1

        if bool(rec.get("is_proxy_negative")) != (lbl == 0):
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "proxy_negative_flag_mismatch",
                    "is_proxy_negative does not match label == 0.",
                    sha,
                )
            )

        if lbl == "unknown" and rec.get("eligible_for_supervised_training"):
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "unknown_marked_training_eligible",
                    "Commit with label 'unknown' marked eligible_for_supervised_training=True.",
                    sha,
                )
            )

        for required_meta in (
            "label_confidence",
            "label_reason",
            "observation_end_date",
            "repository_id",
        ):
            val_meta = rec.get(required_meta)
            if val_meta is None or not str(val_meta).strip():
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "missing_label_provenance",
                        f"Missing required metadata field '{required_meta}'.",
                        sha,
                    )
                )

        feats = rec.get("features")
        if not isinstance(feats, dict):
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "missing_features_dict",
                    "Record missing 'features' dictionary.",
                    sha,
                )
            )
            continue

        missing_schema_keys = set(expected_keys) - set(feats.keys())
        extra_keys = set(feats.keys()) - set(expected_keys)
        if missing_schema_keys or extra_keys:
            errors.append(
                FeatureValidationFinding(
                    "error",
                    "feature_schema_mismatch",
                    f"Schema mismatch (missing={sorted(missing_schema_keys)}, extra={sorted(extra_keys)}).",
                    sha,
                )
            )

        for fname in expected_keys:
            if fname not in feats:
                continue
            val = feats[fname]
            sdef = schema_by_name[fname]
            if val is None:
                missing_counts[fname] += 1
                if not sdef.get("nullable", False):
                    invalid_val_count += 1
                    errors.append(
                        FeatureValidationFinding(
                            "error",
                            "non_nullable_feature_is_null",
                            f"Non-nullable feature '{fname}' is None.",
                            sha,
                            fname,
                        )
                    )
                continue

            if isinstance(val, bool) or not isinstance(val, (int, float)):
                invalid_val_count += 1
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "invalid_feature_type",
                        f"Feature '{fname}' has non-numeric type {type(val).__name__}.",
                        sha,
                        fname,
                    )
                )
                continue

            fval = float(val)
            if math.isnan(fval) or math.isinf(fval):
                invalid_val_count += 1
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "nan_or_inf_feature",
                        f"Feature '{fname}' is NaN or infinite.",
                        sha,
                        fname,
                    )
                )
                continue

            if sdef.get("non_negative", False) and fval < 0.0:
                invalid_val_count += 1
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "negative_count_or_metric",
                        f"Feature '{fname}' has negative value {val}.",
                        sha,
                        fname,
                    )
                )
            numeric_values[fname].append(fval)

        # AST availability check: unsupported or new-only commits must never fabricate AST metrics.
        if "ast_py_files_analyzed" in feats and feats.get("ast_py_files_analyzed") == 0:
            for ast_key in _AST_METRIC_KEYS:
                if ast_key in feats and feats[ast_key] is not None:
                    invalid_val_count += 1
                    errors.append(
                        FeatureValidationFinding(
                            "error",
                            "fabricated_ast_metric_for_unsupported_files",
                            f"'{ast_key}' must be None when ast_py_files_analyzed == 0.",
                            sha,
                            ast_key,
                        )
                    )

        # Temporal & Leakage invariant checks:
        if isinstance(ep, int) and ep > 0:
            if ep == min_epoch:
                for zero_key in (
                    "author_prev_commit_count",
                    "author_prev_bug_inducing_count",
                    "file_prev_changes_sum",
                    "repo_hist_commit_count",
                ):
                    if zero_key in feats and feats[zero_key] not in (0, None):
                        leakage_failed = True
                        errors.append(
                            FeatureValidationFinding(
                                "error",
                                "earliest_commit_has_future_history_leak",
                                f"Earliest commit has non-zero '{zero_key}'={feats[zero_key]}.",
                                sha,
                                zero_key,
                            )
                        )
                for null_key in (
                    "days_since_prev_repo_commit",
                    "author_days_since_prev_commit",
                ):
                    if null_key in feats and feats[null_key] is not None:
                        leakage_failed = True
                        errors.append(
                            FeatureValidationFinding(
                                "error",
                                "earliest_commit_has_future_time_delta",
                                f"Earliest commit '{null_key}' must be None.",
                                sha,
                                null_key,
                            )
                        )

            expected_strict_prior = prior_commits_count_by_epoch.get(ep, 0)
            repo_hist = feats.get("repo_hist_commit_count")
            if isinstance(repo_hist, int) and repo_hist > expected_strict_prior:
                leakage_failed = True
                errors.append(
                    FeatureValidationFinding(
                        "error",
                        "same_or_future_timestamp_repo_leak",
                        f"repo_hist_commit_count={repo_hist} exceeds strict prior commits={expected_strict_prior}.",
                        sha,
                        "repo_hist_commit_count",
                    )
                )

            if earliest_fix_confirm_epoch is not None and ep <= earliest_fix_confirm_epoch:
                for bug_key in (
                    "author_prev_bug_inducing_count",
                    "file_prev_bug_inducing_sum",
                ):
                    if bug_key in feats and feats[bug_key] not in (0, None):
                        leakage_failed = True
                        errors.append(
                            FeatureValidationFinding(
                                "error",
                                "future_bug_confirmation_leak",
                                f"Commit at {ep} <= earliest fix {earliest_fix_confirm_epoch} leaked '{bug_key}'={feats[bug_key]}.",
                                sha,
                                bug_key,
                            )
                        )
            eff_verified_fix_epoch = (
                earliest_verified_fix_epoch
                if earliest_verified_fix_epoch is not None
                else earliest_fix_confirm_epoch
            )
            if eff_verified_fix_epoch is not None and ep <= eff_verified_fix_epoch:
                if "file_prior_bug_fix_sum" in feats and feats["file_prior_bug_fix_sum"] not in (0, None):
                    leakage_failed = True
                    errors.append(
                        FeatureValidationFinding(
                            "error",
                            "future_bug_confirmation_leak",
                            f"Commit at {ep} <= earliest verified fix {eff_verified_fix_epoch} leaked 'file_prior_bug_fix_sum'={feats['file_prior_bug_fix_sum']}.",
                            sha,
                            "file_prior_bug_fix_sum",
                        )
                    )

    total_recs = len(records)
    missing_stats: dict[str, dict[str, Any]] = {}
    ranges: dict[str, dict[str, Any]] = {}

    for fname in expected_keys:
        mc = missing_counts[fname]
        missing_stats[fname] = {
            "missing_count": mc,
            "missing_rate": round(mc / total_recs, 6) if total_recs else 0.0,
        }
        vals = numeric_values[fname]
        if vals:
            ranges[fname] = {
                "non_null_count": len(vals),
                "min": min(vals),
                "max": max(vals),
                "mean": round(sum(vals) / len(vals), 6),
            }
        else:
            ranges[fname] = {"non_null_count": 0, "min": None, "max": None, "mean": None}

    if commits is not None and len(commits) != len(records):
        warnings.append(
            FeatureValidationFinding(
                "warning",
                "commit_count_delta",
                f"Input commits ({len(commits)}) vs output feature records ({len(records)}).",
            )
        )

    return FeatureQualitySummary(
        repository_id=repository_id,
        validated_at_utc=datetime.now(timezone.utc).isoformat(),
        passed=(len(errors) == 0),
        leakage_checks_passed=not leakage_failed,
        total_input_commits=expected_commit_count if expected_commit_count is not None else len(records),
        total_feature_records=total_recs,
        unique_commit_shas=len(seen_shas),
        positive_count=pos_count,
        proxy_negative_count=neg_count,
        unknown_count=unk_count,
        supervised_training_eligible_count=pos_count + neg_count,
        feature_count=len(expected_keys),
        invalid_value_count=invalid_val_count,
        error_count=len(errors),
        warning_count=len(warnings),
        missing_value_stats=missing_stats,
        feature_ranges=ranges,
        errors=[e.to_dict() for e in errors],
        warnings=[w.to_dict() for w in warnings],
    )
