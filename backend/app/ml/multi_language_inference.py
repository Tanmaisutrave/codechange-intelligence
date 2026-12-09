"""Experimental opt-in multi-language commit feature extraction and inference (never touches production)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from fastapi import status
import numpy as np

from app.core.exceptions import AppError
from app.ml.cross_language_features import (
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    extract_cross_language_single_commit_features,
    get_experimental_schema_columns,
)
from app.ml.diff_hunk_extractor import (
    CommitDiffHunkStats,
    extract_diff_hunk_stats_for_commit,
)
from app.ml.language_detection import analyze_commit_languages
from app.ml.language_parsers import ParserRegistry
from app.services.prediction_service import classify_risk_category
from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.explainability.feature_mapping import raw_dict_to_matrix
from ml.features.ast_features import GitBlobReader
from ml.features.developer_features import DeveloperHistoryTracker
from ml.features.file_history_features import FileHistoryTracker
from ml.features.temporal_features import TemporalHistoryTracker
from app.ml.experimental_model_cache import get_or_load_pipeline

SUPPORTED_EXPERIMENTAL_SCHEMAS: frozenset[str] = frozenset(
    {SCHEMA_SET_B_ID, SCHEMA_SET_C_ID}
)


@dataclass(slots=True)
class MultiLanguageFeatureResult:
    commit: ExtractedCommitRecord
    feature_schema_version: str
    features: dict[str, Any]
    missing_features: list[str]
    prior_commits_used: int
    future_commits_excluded: int
    language_composition: dict[str, Any]
    parser_coverage: dict[str, Any]
    quality_metadata: dict[str, Any]


def build_multi_language_inference_features(
    *,
    target_commit: ExtractedCommitRecord,
    commits_history: Sequence[ExtractedCommitRecord],
    repo_dir: Path | None,
    feature_schema_version: str,
    traces: Sequence[dict[str, Any]] = (),
    verified_fix_shas: set[str] | None = None,
) -> MultiLanguageFeatureResult:
    """Compute strict < t_c point-in-time cross-language features for a single commit."""
    if feature_schema_version not in SUPPORTED_EXPERIMENTAL_SCHEMAS:
        raise AppError(
            code="unsupported_experimental_schema",
            message=(
                f"Unsupported experimental schema '{feature_schema_version}'. "
                f"Supported: {sorted(SUPPORTED_EXPERIMENTAL_SCHEMAS)}."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    expected_columns = get_experimental_schema_columns(feature_schema_version)
    t_c = int(target_commit.author_timestamp_epoch)
    target_sha = target_commit.commit_sha

    strict_prior = [
        c
        for c in commits_history
        if c.commit_sha != target_sha and int(c.author_timestamp_epoch) < t_c
    ]
    future_excluded = len(commits_history) - len(strict_prior) - (
        1 if any(c.commit_sha == target_sha for c in commits_history) else 0
    )
    strict_prior.sort(key=lambda c: (int(c.author_timestamp_epoch), c.commit_sha))

    verified_fixes = verified_fix_shas or set()
    prior_shas = {c.commit_sha for c in strict_prior}
    commit_confirm_map: dict[str, int] = {}
    file_confirm_map: dict[str, dict[str, int]] = {}
    for tr in traces:
        if tr.get("szz_status") != "accepted":
            continue
        fix_ep = tr.get("fixing_commit_timestamp_epoch")
        cand_sha = tr.get("candidate_commit_sha")
        if fix_ep is None or not cand_sha or cand_sha not in prior_shas:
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

    batches: list[list[ExtractedCommitRecord]] = []
    for c in strict_prior:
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
                c, bug_inducing_confirm_epoch=commit_confirm_map.get(sha)
            )
            file_tracker.commit_update(
                c,
                bug_inducing_file_confirm_epochs=file_confirm_map.get(sha),
                is_verified_bug_fix=(sha in verified_fixes),
            )
            temporal_tracker.commit_update(c)

    git_available = repo_dir is not None and (repo_dir / ".git").exists()
    hunk_stats = (
        extract_diff_hunk_stats_for_commit(repo_dir, target_sha)
        if git_available and repo_dir is not None
        else CommitDiffHunkStats(
            commit_sha=target_sha,
            diff_hunk_count=0,
            avg_diff_hunk_size=0.0,
            max_diff_hunk_size=0,
        )
    )

    lang_summary = analyze_commit_languages(target_commit.changed_files)
    use_structural = feature_schema_version == SCHEMA_SET_C_ID

    if git_available and repo_dir is not None:
        with GitBlobReader(repo_dir) as reader, ParserRegistry() as preg:
            parser_caps = preg.capability_summary()
            full_feats, _lang_meta = extract_cross_language_single_commit_features(
                commit=target_commit,
                hunk_stats=hunk_stats,
                dev_tracker=dev_tracker,
                file_tracker=file_tracker,
                temporal_tracker=temporal_tracker,
                blob_reader=reader,
                parser_registry=preg if use_structural else None,
            )
    else:
        with ParserRegistry() as preg:
            parser_caps = preg.capability_summary()
        full_feats, _lang_meta = extract_cross_language_single_commit_features(
            commit=target_commit,
            hunk_stats=hunk_stats,
            dev_tracker=dev_tracker,
            file_tracker=file_tracker,
            temporal_tracker=temporal_tracker,
            blob_reader=None,
            parser_registry=None,
        )

    ordered_features = {col: full_feats.get(col) for col in expected_columns}
    missing_features = [col for col, val in ordered_features.items() if val is None]

    # Build honest parser coverage & quality telemetry
    parsed_files = int(full_feats.get("struct_parsed_files_count") or 0) if use_structural else 0
    parse_errors = int(full_feats.get("struct_parse_errors") or 0) if use_structural else 0
    unavail_files = (
        int(full_feats.get("struct_parser_unavailable_files") or 0)
        if use_structural
        else 0
    )
    unsup_or_new = (
        int(full_feats.get("struct_unsupported_or_new_files") or 0)
        if use_structural
        else lang_summary.total_files
    )
    struct_cov_ratio = (
        float(full_feats.get("struct_coverage_ratio") or 0.0)
        if use_structural
        else None
    )

    quality_warnings: list[str] = []
    inadequate_cov = False
    if not git_available:
        inadequate_cov = True
        quality_warnings.append(
            "Local Git repository directory is unavailable; pre-commit LOC, diff hunks, and AST parsing could not run."
        )
    if use_structural and lang_summary.source_code_file_count > 0 and parsed_files == 0:
        inadequate_cov = True
        quality_warnings.append(
            "Commit contains source files, but 0 pre-commit source files were structurally parsed "
            "(newly added files, syntax errors, or unsupported source languages); structural AST features remain null."
        )
    if parse_errors > 0:
        quality_warnings.append(
            f"{parse_errors} pre-commit source file(s) failed syntax parsing; null AST metrics were preserved without fabricating zeros."
        )
    if unavail_files > 0:
        quality_warnings.append(
            f"{unavail_files} source file(s) used a language whose parser runtime is currently unavailable."
        )
    if len(strict_prior) == 0:
        quality_warnings.append(
            "Target commit is the earliest observed commit (0 prior history commits); historical recency metrics remain null."
        )

    lang_composition = {
        "total_files": lang_summary.total_files,
        "non_binary_files": lang_summary.non_binary_file_count,
        "binary_files": lang_summary.binary_file_count,
        "source_code_files": lang_summary.source_code_file_count,
        "docs_config_files": lang_summary.docs_config_file_count,
        "unknown_files": lang_summary.unknown_file_count,
        "primary_language": lang_summary.primary_language,
        "primary_source_language": lang_summary.primary_source_language,
        "is_mixed_language": lang_summary.is_mixed_language,
        "counts_by_language": lang_summary.counts_by_language,
        "proportions_by_language": lang_summary.proportions_by_language,
    }
    parser_coverage = {
        "structural_parsing_enabled": use_structural,
        "parsed_files_count": parsed_files,
        "parse_error_files_count": parse_errors,
        "parser_unavailable_files_count": unavail_files,
        "unsupported_or_new_files_count": unsup_or_new,
        "structural_coverage_ratio": struct_cov_ratio,
        "parser_capabilities": parser_caps,
    }
    quality_metadata = {
        "feature_count_expected": len(expected_columns),
        "missing_feature_count": len(missing_features),
        "missing_features": missing_features,
        "unsupported_language_file_count": lang_summary.unknown_file_count,
        "prior_commits_used": len(strict_prior),
        "future_commits_excluded": max(0, future_excluded),
        "inadequate_feature_coverage": inadequate_cov,
        "warnings": quality_warnings,
    }

    return MultiLanguageFeatureResult(
        commit=target_commit,
        feature_schema_version=feature_schema_version,
        features=ordered_features,
        missing_features=missing_features,
        prior_commits_used=len(strict_prior),
        future_commits_excluded=max(0, future_excluded),
        language_composition=lang_composition,
        parser_coverage=parser_coverage,
        quality_metadata=quality_metadata,
    )


def run_experimental_pipeline_prediction(
    *,
    model_entry: dict[str, Any],
    artifact_path: Path,
    feature_result: MultiLanguageFeatureResult,
) -> dict[str, Any]:
    """Execute verified experimental model pipeline cleanly with explicit schema validation."""
    expected_schema = str(model_entry["feature_schema_version"])
    if feature_result.feature_schema_version != expected_schema:
        raise AppError(
            code="incompatible_feature_schema",
            message=(
                f"Experimental model '{model_entry['model_id']}' requires schema "
                f"'{expected_schema}', got '{feature_result.feature_schema_version}'."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    expected_cols = get_experimental_schema_columns(expected_schema)
    pipeline = get_or_load_pipeline(artifact_path, expected_sha256=str(model_entry.get("artifact_sha256") or ""))
    prep = pipeline.named_steps.get("preprocess")
    imputer = prep.named_steps.get("imputer") if prep and hasattr(prep, "named_steps") else None
    if imputer is not None and int(getattr(imputer, "n_features_in_", len(expected_cols))) != len(
        expected_cols
    ):
        raise AppError(
            code="experimental_model_dimension_mismatch",
            message=(
                f"Loaded pipeline expects {imputer.n_features_in_} base features, "
                f"but schema '{expected_schema}' defines {len(expected_cols)}."
            ),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    X = raw_dict_to_matrix(feature_result.features, expected_cols)
    clf = pipeline.named_steps["classifier"]
    classes = list(getattr(clf, "classes_", [0, 1]))
    pos_idx = classes.index(1) if 1 in classes else 0
    probs = pipeline.predict_proba(X)[:, pos_idx]
    score = float(np.clip(probs[0], 0.0, 1.0))

    threshold = float(model_entry["selected_threshold"])
    risk_category, predicted_class, cls_result = classify_risk_category(score, threshold)
    cal_status = str(model_entry.get("calibration_status") or "uncalibrated")

    return {
        "predicted_risk_score": round(score, 8),
        "risk_category": risk_category,
        "classification_result": cls_result,
        "predicted_class": predicted_class,
        "prediction_threshold": threshold,
        "calibration_status": cal_status,
        "probability_calibrated": cal_status in {"platt_sigmoid", "isotonic"},
        "prediction_timestamp": datetime.now(timezone.utc),
    }
