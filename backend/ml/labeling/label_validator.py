"""Validation and quality summary reporting for Refined SZZ labeling outputs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import re
from typing import Any, Sequence

from ml.labeling.bug_fix_identifier import BugFixingCandidate
from ml.labeling.label_generator import CommitDefectLabel
from ml.labeling.szz_tracer import SzzTraceRecord, SzzTracingStats

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_VALID_CONFIDENCES = frozenset({"high", "medium", "low", "proxy_negative", "none"})

SZZ_PIPELINE_LIMITATIONS = [
    "Addition-only fixes (where pre-existing source lines are neither modified nor deleted) cannot be traced via git blame and are recorded as uncertain rather than producing false negative/positive blame.",
    "Squash-merged or rebased PRs map the entire PR change onto a single commit; multi-contributor blame inside large PRs is treated cautiously and rejected/marked uncertain above threshold.",
    "Proxy negative (0) labels require >= 180 days of observation without a traced bug fix, which cannot guarantee absence of latent/unreported/silent defects.",
    "Non-production paths (docs, tests, lockfiles, generated files, CI config) and whitespace/comment/formatting-only diffs are excluded from bug-inducing attribution.",
    "Commits within the final 180 days before the snapshot timestamp are marked 'unknown' and excluded from supervised training to prevent right-censoring bias.",
]


@dataclass(slots=True)
class ValidationFinding:
    severity: str
    code: str
    message: str
    commit_sha: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class LabelQualityReport:
    repository_id: str
    validated_at_utc: str
    passed: bool
    observation_window_days: int
    observation_end_utc: str
    total_commits: int
    unique_commit_labels: int
    positive_labels: int
    negative_labels: int
    unknown_labels: int
    supervised_training_eligible: int
    total_fixing_candidates: int
    verified_fixing_commits: int
    rejected_fixing_candidates: int
    uncertain_fixing_candidates: int
    total_szz_traces: int
    accepted_szz_traces: int
    uncertain_szz_traces: int
    rejected_chronology_traces: int
    rejected_filtered_traces: int
    unique_bug_inducing_commits: int
    label_distribution: dict[str, int]
    unknown_status_breakdown: dict[str, int]
    confidence_distribution: dict[str, int]
    filter_counts: dict[str, int]
    fixing_rejection_reasons: dict[str, int]
    error_count: int
    warning_count: int
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=lambda: list(SZZ_PIPELINE_LIMITATIONS))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_szz_outputs(
    *,
    repository_id: str,
    labels: Sequence[CommitDefectLabel],
    fixing_candidates: Sequence[BugFixingCandidate],
    traces: Sequence[SzzTraceRecord],
    tracing_stats: SzzTracingStats,
    observation_window_days: int,
    snapshot_epoch: int,
    additional_limitations: Sequence[str] | None = None,
) -> LabelQualityReport:
    """Validate label integrity, chronology, provenance, and observation-window rules."""
    errors: list[ValidationFinding] = []
    warnings: list[ValidationFinding] = []

    seen_label_shas: set[str] = set()
    accepted_trace_shas: set[str] = set()
    pos_shas: set[str] = set()
    neg_shas: set[str] = set()

    for tr in traces:
        if not _SHA40_RE.match(tr.fixing_commit_sha):
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_fixing_sha",
                    f"Trace has invalid fixing SHA '{tr.fixing_commit_sha}'.",
                    tr.fixing_commit_sha,
                )
            )
        if not tr.file_path or not tr.file_path.strip():
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_trace_file_path",
                    "SZZ trace record has empty file_path.",
                    tr.fixing_commit_sha,
                )
            )
        if tr.candidate_commit_sha is not None and not _SHA40_RE.match(tr.candidate_commit_sha):
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_candidate_sha",
                    f"Trace has invalid candidate SHA '{tr.candidate_commit_sha}'.",
                    tr.candidate_commit_sha,
                )
            )
        if tr.szz_status == "accepted":
            if not tr.candidate_commit_sha:
                errors.append(
                    ValidationFinding(
                        "error",
                        "accepted_trace_missing_candidate",
                        "Accepted SZZ trace lacks candidate_commit_sha.",
                        tr.fixing_commit_sha,
                    )
                )
            else:
                accepted_trace_shas.add(tr.candidate_commit_sha)
            if (
                tr.candidate_commit_timestamp_epoch is None
                or tr.candidate_commit_timestamp_epoch >= tr.fixing_commit_timestamp_epoch
            ):
                errors.append(
                    ValidationFinding(
                        "error",
                        "chronological_violation_in_trace",
                        "Accepted trace candidate timestamp is not strictly before fixing commit.",
                        tr.candidate_commit_sha,
                    )
                )
            if (
                tr.earliest_evidence_epoch is not None
                and tr.candidate_commit_timestamp_epoch is not None
                and tr.candidate_commit_timestamp_epoch >= tr.earliest_evidence_epoch
            ):
                errors.append(
                    ValidationFinding(
                        "error",
                        "chronological_violation_vs_evidence",
                        "Accepted trace candidate timestamp violates linked issue/PR timestamp.",
                        tr.candidate_commit_sha,
                    )
                )

    for fc in fixing_candidates:
        if fc.verification_status in ("rejected", "uncertain") and not (fc.reason or "").strip():
            errors.append(
                ValidationFinding(
                    "error",
                    "unexplained_fixing_candidate",
                    f"{fc.verification_status} fixing candidate lacks explanation.",
                    fc.commit_sha or None,
                )
            )
        if fc.verification_status == "verified" and not _SHA40_RE.match(fc.commit_sha):
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_verified_fix_sha",
                    f"Verified fixing candidate has invalid SHA '{fc.commit_sha}'.",
                    fc.commit_sha,
                )
            )

    label_dist: dict[str, int] = {"1": 0, "0": 0, "unknown": 0}
    unknown_breakdown: dict[str, int] = {}
    conf_dist: dict[str, int] = {}

    for lbl in labels:
        sha = lbl.commit_sha
        if not _SHA40_RE.match(sha):
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_commit_sha",
                    f"Label commit_sha '{sha}' is not 40-char lowercase hex.",
                    sha,
                )
            )
        if sha in seen_label_shas:
            errors.append(
                ValidationFinding(
                    "error",
                    "duplicate_commit_label",
                    f"Duplicate commit label emitted for {sha}.",
                    sha,
                )
            )
        seen_label_shas.add(sha)

        if lbl.confidence not in _VALID_CONFIDENCES:
            errors.append(
                ValidationFinding(
                    "error",
                    "invalid_confidence",
                    f"Invalid confidence tier '{lbl.confidence}'.",
                    sha,
                )
            )
        if not lbl.provenance or not lbl.reason.strip():
            errors.append(
                ValidationFinding(
                    "error",
                    "missing_provenance",
                    "Commit label missing provenance or reason.",
                    sha,
                )
            )

        key = str(lbl.label)
        label_dist[key] = label_dist.get(key, 0) + 1
        conf_dist[lbl.confidence] = conf_dist.get(lbl.confidence, 0) + 1

        if lbl.label == 1:
            pos_shas.add(sha)
            fix_refs = lbl.provenance.get("fixing_commit_shas") or []
            if not fix_refs:
                errors.append(
                    ValidationFinding(
                        "error",
                        "positive_missing_fixing_reference",
                        "Positive label (1) has no fixing_commit_shas in provenance.",
                        sha,
                    )
                )
            if sha not in accepted_trace_shas:
                errors.append(
                    ValidationFinding(
                        "error",
                        "positive_without_accepted_trace",
                        "Positive label (1) has no corresponding accepted SZZ trace.",
                        sha,
                    )
                )
        elif lbl.label == 0:
            neg_shas.add(sha)
            age_days = (snapshot_epoch - lbl.commit_timestamp_epoch) / 86400.0
            if age_days < float(observation_window_days):
                errors.append(
                    ValidationFinding(
                        "error",
                        "negative_violates_observation_window",
                        f"Negative label (0) only elapsed {age_days:.2f}d (< {observation_window_days}d).",
                        sha,
                    )
                )
            if sha in accepted_trace_shas:
                errors.append(
                    ValidationFinding(
                        "error",
                        "negative_conflicts_with_accepted_trace",
                        "Negative label (0) conflicts with accepted SZZ trace.",
                        sha,
                    )
                )
        else:
            unknown_breakdown[lbl.label_status] = (
                unknown_breakdown.get(lbl.label_status, 0) + 1
            )

    conflicts = pos_shas & neg_shas
    for c_sha in sorted(conflicts):
        errors.append(
            ValidationFinding(
                "error",
                "positive_negative_conflict",
                "Commit received both positive (1) and negative (0) labels.",
                c_sha,
            )
        )

    verified_count = sum(1 for c in fixing_candidates if c.verification_status == "verified")
    rejected_count = sum(1 for c in fixing_candidates if c.verification_status == "rejected")
    uncertain_count = sum(1 for c in fixing_candidates if c.verification_status == "uncertain")

    fixing_rejection_reasons: dict[str, int] = {}
    for fc in fixing_candidates:
        if fc.verification_status in ("rejected", "uncertain"):
            fixing_rejection_reasons[fc.reason] = (
                fixing_rejection_reasons.get(fc.reason, 0) + 1
            )

    limitations = list(SZZ_PIPELINE_LIMITATIONS)
    if additional_limitations:
        limitations.extend(additional_limitations)

    if label_dist.get("1", 0) == 0:
        warnings.append(
            ValidationFinding(
                "warning",
                "zero_positive_labels",
                "Zero positive (1) bug-inducing commits were traced; verify issue/PR linkage coverage.",
            )
        )

    return LabelQualityReport(
        repository_id=repository_id,
        validated_at_utc=datetime.now(timezone.utc).isoformat(),
        passed=len(errors) == 0,
        observation_window_days=observation_window_days,
        observation_end_utc=datetime.fromtimestamp(
            snapshot_epoch, tz=timezone.utc
        ).isoformat(),
        total_commits=len(labels),
        unique_commit_labels=len(seen_label_shas),
        positive_labels=label_dist.get("1", 0),
        negative_labels=label_dist.get("0", 0),
        unknown_labels=label_dist.get("unknown", 0),
        supervised_training_eligible=label_dist.get("1", 0) + label_dist.get("0", 0),
        total_fixing_candidates=len(fixing_candidates),
        verified_fixing_commits=verified_count,
        rejected_fixing_candidates=rejected_count,
        uncertain_fixing_candidates=uncertain_count,
        total_szz_traces=len(traces),
        accepted_szz_traces=tracing_stats.accepted_traces,
        uncertain_szz_traces=tracing_stats.uncertain_traces,
        rejected_chronology_traces=tracing_stats.rejected_chronology_traces,
        rejected_filtered_traces=tracing_stats.rejected_filtered_traces,
        unique_bug_inducing_commits=tracing_stats.unique_blamed_candidate_commits,
        label_distribution=label_dist,
        unknown_status_breakdown=unknown_breakdown,
        confidence_distribution=conf_dist,
        filter_counts=dict(tracing_stats.filter_counts),
        fixing_rejection_reasons=fixing_rejection_reasons,
        error_count=len(errors),
        warning_count=len(warnings),
        errors=[e.to_dict() for e in errors],
        warnings=[w.to_dict() for w in warnings],
        limitations=limitations,
    )
