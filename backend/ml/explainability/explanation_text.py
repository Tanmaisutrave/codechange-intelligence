"""Human-readable non-causal explanation statements derived from actual SHAP contributions."""

from __future__ import annotations

from typing import Any

FEATURE_HUMAN_LABELS: dict[str, str] = {
    "files_changed": "number of changed files",
    "lines_added": "added lines count",
    "lines_deleted": "deleted lines count",
    "total_churn": "total code churn (additions + deletions)",
    "avg_churn_per_file": "average churn per file",
    "max_file_churn": "maximum single-file churn",
    "files_added": "newly added files count",
    "files_modified": "modified files count",
    "files_deleted": "deleted files count",
    "files_renamed": "renamed files count",
    "directories_affected": "number of affected directories",
    "extensions_affected": "number of distinct file extensions",
    "msg_length": "commit message length",
    "msg_word_count": "commit message word count",
    "msg_has_fix_token": "fix/bug keyword presence in commit message",
    "msg_has_feat_token": "feature keyword presence in commit message",
    "msg_has_refactor_token": "refactor/lint keyword presence in commit message",
    "msg_has_docs_token": "documentation keyword presence in commit message",
    "msg_has_test_token": "test keyword presence in commit message",
    "is_merge_commit": "merge-commit indicator",
    "num_parents": "parent commit count",
    "author_prev_commit_count": "author prior commit count",
    "author_prev_bug_inducing_count": "author prior confirmed bug-inducing commits",
    "author_prev_commits_30d": "author prior 30-day commit activity",
    "author_prev_commit_freq_per_day": "author historical commit rate",
    "author_days_since_prev_commit": "days since author's previous commit",
    "author_prev_modified_files_count": "distinct files previously touched by author",
    "changed_files_distinct_prev_contributors": "distinct historical contributors to changed files",
    "file_prev_changes_sum": "cumulative prior modifications on changed files",
    "file_prev_changes_mean": "mean prior modifications per changed file",
    "file_prev_changes_max": "maximum prior modifications on any changed file",
    "file_prev_bug_inducing_sum": "cumulative prior defect-linked changes on changed files",
    "file_prev_bug_inducing_max": "maximum prior defect-linked changes on any changed file",
    "file_days_since_last_mod_min": "minimum days since prior modification of changed files",
    "file_days_since_last_mod_mean": "mean days since prior modification of changed files",
    "file_prev_authors_mean": "mean prior author count per changed file",
    "file_prev_authors_max": "maximum prior author count on any changed file",
    "file_hist_churn_sum": "cumulative historical churn of changed files",
    "file_hist_churn_mean": "mean historical churn per changed file",
    "file_hist_churn_max": "maximum historical churn among changed files",
    "file_hist_avg_churn_mean": "mean historical average churn per change",
    "file_hist_avg_churn_max": "maximum historical average churn per change",
    "file_hist_change_freq_30d_sum": "recent 30-day modification frequency across changed files",
    "file_hist_change_freq_30d_max": "maximum 30-day modification frequency on a changed file",
    "file_prior_bug_fix_sum": "cumulative prior bug-fix commits on changed files",
    "file_prior_bug_fix_max": "maximum prior bug-fix commits on any changed file",
    "file_change_entropy": "file-level change entropy",
    "directory_change_entropy": "directory-level change entropy",
    "developer_change_entropy": "author historical dispersion entropy",
    "ast_py_files_analyzed": "pre-existing Python files analyzed via parent AST",
    "ast_unsupported_or_new_files": "non-Python, binary, or newly added files count",
    "ast_parse_errors": "pre-commit Python AST parse errors",
    "ast_function_count_sum": "pre-commit Python function count",
    "ast_class_count_sum": "pre-commit Python class count",
    "ast_max_nesting_depth_max": "pre-commit maximum Python AST nesting depth",
    "ast_avg_function_length_mean": "pre-commit mean Python function length",
    "ast_max_function_length_max": "pre-commit maximum Python function length",
    "ast_conditional_count_sum": "pre-commit Python conditional count",
    "ast_loop_count_sum": "pre-commit Python loop count",
    "ast_exception_handling_count_sum": "pre-commit Python exception-handling nodes",
    "ast_import_count_sum": "pre-commit Python import count",
    "commit_hour_utc": "commit hour (UTC)",
    "commit_day_of_week": "commit day of week",
    "is_weekend": "weekend commit indicator",
    "days_since_prev_repo_commit": "days since previous repository commit",
    "repo_hist_commit_count": "historical repository commit count",
    "repo_hist_commits_7d": "repository commits in prior 7 days",
    "repo_hist_commits_30d": "repository commits in prior 30 days",
}

NON_CAUSAL_DISCLAIMER = (
    "Note: SHAP contributions describe how input features moved this model's predicted "
    "risk score relative to the training baseline; they do not establish causality or prove a software defect."
)


def _format_value(val: Any) -> str:
    if val is None:
        return "unavailable (null)"
    if isinstance(val, float):
        return f"{val:.3f}" if abs(val) < 100 else f"{val:.1f}"
    return str(val)


def format_contributor_statement(
    contrib: dict[str, Any],
    *,
    output_space: str,
) -> str:
    """Create a factual, non-causal statement from a single feature's SHAP record."""
    feat = str(contrib["feature"])
    label = FEATURE_HUMAN_LABELS.get(feat, feat.replace("_", " "))
    raw_val = contrib.get("raw_value")
    shap_val = float(contrib["shap_value"])
    direction = "increased" if shap_val >= 0 else "reduced"
    unit = "log-odds" if output_space == "log_odds" else "risk score"

    if raw_val is None or contrib.get("is_missing"):
        return (
            f"Unavailable {label} ({feat}=null, captured via missingness indicator) "
            f"{direction} the predicted {unit} ({shap_val:+.4f})."
        )
    return (
        f"Observed {label} ({feat}={_format_value(raw_val)}) "
        f"{direction} the predicted {unit} ({shap_val:+.4f})."
    )


def build_human_readable_summary(
    *,
    predicted_probability: float,
    selected_threshold: float,
    predicted_class: int,
    model_name: str,
    output_space: str,
    top_positive: list[dict[str, Any]],
    top_negative: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate structured non-causal explanation text and bullet statements."""
    risk_tier_label = "elevated risk (predicted 1)" if predicted_class == 1 else "lower risk (predicted 0)"
    pos_statements = [
        format_contributor_statement(c, output_space=output_space) for c in top_positive
    ]
    neg_statements = [
        format_contributor_statement(c, output_space=output_space) for c in top_negative
    ]

    headline = (
        f"Model '{model_name}' assigned a {predicted_probability:.1%} defect-risk probability "
        f"(threshold {selected_threshold:.2f} -> {risk_tier_label})."
    )
    if pos_statements:
        headline += " Primary risk-increasing signals: " + "; ".join(pos_statements[:2])
    if neg_statements:
        headline += " Primary risk-reducing signals: " + "; ".join(neg_statements[:2])

    return {
        "headline": f"{headline} {NON_CAUSAL_DISCLAIMER}",
        "positive_risk_statements": pos_statements,
        "negative_risk_statements": neg_statements,
        "disclaimer": NON_CAUSAL_DISCLAIMER,
    }
