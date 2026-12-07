"""Commit-level 3-state defect label generation with temporal and leakage safeguards."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal, Sequence

from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.labeling.bug_fix_identifier import BugFixingCandidate
from ml.labeling.szz_tracer import SzzTraceRecord

CommitLabelValue = Literal[1, 0, "unknown"]
LabelConfidenceTier = Literal["high", "medium", "low", "proxy_negative", "none"]


def _epoch_to_utc(epoch: int | None) -> str | None:
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


@dataclass(slots=True)
class CommitDefectLabel:
    """Final commit-level target record separating label provenance from model features."""

    repository_id: str
    commit_sha: str
    commit_timestamp_epoch: int
    commit_timestamp_utc: str
    label: CommitLabelValue
    label_status: str
    confidence: LabelConfidenceTier
    eligible_for_supervised_training: bool
    reason: str
    observation_window_days: int
    observation_days_elapsed: float
    observation_end_utc: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def generate_commit_labels(
    commits: Sequence[ExtractedCommitRecord],
    fixing_candidates: Sequence[BugFixingCandidate],
    traces: Sequence[SzzTraceRecord],
    *,
    snapshot_epoch: int | None = None,
    observation_window_days: int = 180,
    issue_tracking_verified: bool = True,
    github_acquisition_complete: bool = True,
) -> list[CommitDefectLabel]:
    """Generate mutually exclusive 1 / 0 / unknown labels enforcing 180-day window."""
    if snapshot_epoch is None:
        snapshot_epoch = max(
            (c.author_timestamp_epoch for c in commits),
            default=int(datetime.now(timezone.utc).timestamp()),
        )

    observation_end_utc = _epoch_to_utc(snapshot_epoch) or ""
    window_seconds = observation_window_days * 86400

    accepted_by_cand: dict[str, list[SzzTraceRecord]] = {}
    uncertain_by_cand: dict[str, list[SzzTraceRecord]] = {}
    for tr in traces:
        if not tr.candidate_commit_sha:
            continue
        if tr.szz_status == "accepted":
            accepted_by_cand.setdefault(tr.candidate_commit_sha, []).append(tr)
        elif tr.szz_status == "uncertain":
            uncertain_by_cand.setdefault(tr.candidate_commit_sha, []).append(tr)

    uncertain_or_tangled_fix_by_sha: dict[str, BugFixingCandidate] = {}
    for fc in fixing_candidates:
        if fc.commit_sha and (
            fc.verification_status == "uncertain"
            or (
                fc.verification_status == "rejected"
                and "Oversized" in fc.reason
            )
        ):
            uncertain_or_tangled_fix_by_sha[fc.commit_sha] = fc

    seen_shas: set[str] = set()
    labels: list[CommitDefectLabel] = []

    for commit in commits:
        sha = commit.commit_sha
        if sha in seen_shas:
            continue
        seen_shas.add(sha)

        commit_epoch = commit.author_timestamp_epoch
        age_seconds = snapshot_epoch - commit_epoch
        days_elapsed = round(age_seconds / 86400.0, 2)

        acc_traces = accepted_by_cand.get(sha, [])
        unc_traces = uncertain_by_cand.get(sha, [])

        if acc_traces:
            has_high = any(t.confidence == "high" for t in acc_traces)
            conf: LabelConfidenceTier = "high" if has_high else "medium"
            fixing_shas = sorted({t.fixing_commit_sha for t in acc_traces})
            issue_nums = sorted({n for t in acc_traces for n in t.issue_numbers})
            pr_nums = sorted({n for t in acc_traces for n in t.pr_numbers})
            blamed_files = sorted({t.file_path for t in acc_traces})
            blamed_lines = sum(t.blamed_line_count for t in acc_traces)
            evidence_epochs = [
                t.earliest_evidence_epoch
                for t in acc_traces
                if t.earliest_evidence_epoch is not None
            ]
            fix_epochs = [t.fixing_commit_timestamp_epoch for t in acc_traces]

            labels.append(
                CommitDefectLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    label=1,
                    label_status="supported_bug_inducing",
                    confidence=conf,
                    eligible_for_supervised_training=True,
                    reason="Commit traced as bug-inducing via accepted Refined SZZ blame from verified fixing commit(s).",
                    observation_window_days=observation_window_days,
                    observation_days_elapsed=days_elapsed,
                    observation_end_utc=observation_end_utc,
                    provenance={
                        "szz_variant": "refined_szz_v2",
                        "fixing_commit_shas": fixing_shas,
                        "issue_numbers": issue_nums,
                        "pr_numbers": pr_nums,
                        "blamed_files": blamed_files,
                        "blamed_line_count": blamed_lines,
                        "accepted_trace_count": len(acc_traces),
                        "uncertain_trace_count": len(unc_traces),
                        "earliest_evidence_timestamp_utc": _epoch_to_utc(
                            min(evidence_epochs) if evidence_epochs else None
                        ),
                        "latest_fixing_timestamp_utc": _epoch_to_utc(
                            max(fix_epochs) if fix_epochs else None
                        ),
                        "future_evidence_leakage_guard": "Label provenance timestamps strictly follow commit_timestamp_utc; excluded from feature inputs.",
                    },
                )
            )
            continue

        if unc_traces:
            labels.append(
                CommitDefectLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    label="unknown",
                    label_status="uncertain_szz_trace",
                    confidence="none",
                    eligible_for_supervised_training=False,
                    reason=(
                        "Commit was only implicated by uncertain/diffuse SZZ traces "
                        "(excluded from supervised training rather than forced to 1 or 0)."
                    ),
                    observation_window_days=observation_window_days,
                    observation_days_elapsed=days_elapsed,
                    observation_end_utc=observation_end_utc,
                    provenance={
                        "szz_variant": "refined_szz_v2",
                        "uncertain_fixing_shas": sorted(
                            {t.fixing_commit_sha for t in unc_traces}
                        ),
                        "uncertain_reasons": sorted({t.reason for t in unc_traces}),
                        "uncertain_trace_count": len(unc_traces),
                    },
                )
            )
            continue

        if sha in uncertain_or_tangled_fix_by_sha:
            fc = uncertain_or_tangled_fix_by_sha[sha]
            labels.append(
                CommitDefectLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    label="unknown",
                    label_status="uncertain_or_tangled_fix_candidate",
                    confidence="none",
                    eligible_for_supervised_training=False,
                    reason=f"Commit has unverified or oversized fix candidate evidence ({fc.reason}); excluded from negative labeling.",
                    observation_window_days=observation_window_days,
                    observation_days_elapsed=days_elapsed,
                    observation_end_utc=observation_end_utc,
                    provenance={
                        "szz_variant": "refined_szz_v2",
                        "fix_verification_status": fc.verification_status,
                        "evidence_sources": fc.evidence_sources,
                        "pr_numbers": fc.pr_numbers,
                        "issue_numbers": fc.issue_numbers,
                    },
                )
            )
            continue

        if not issue_tracking_verified:
            labels.append(
                CommitDefectLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    label="unknown",
                    label_status="unverified_issue_tracking",
                    confidence="none",
                    eligible_for_supervised_training=False,
                    reason="Issue/PR tracking not verified for repository; cannot assign proxy negative label.",
                    observation_window_days=observation_window_days,
                    observation_days_elapsed=days_elapsed,
                    observation_end_utc=observation_end_utc,
                    provenance={
                        "szz_variant": "refined_szz_v2",
                        "github_acquisition_complete": github_acquisition_complete,
                    },
                )
            )
            continue

        if age_seconds < window_seconds:
            labels.append(
                CommitDefectLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    label="unknown",
                    label_status="incomplete_observation_window",
                    confidence="none",
                    eligible_for_supervised_training=False,
                    reason=(
                        f"Incomplete observation window ({days_elapsed}d < {observation_window_days}d required); "
                        "young commit marked unknown rather than clean."
                    ),
                    observation_window_days=observation_window_days,
                    observation_days_elapsed=days_elapsed,
                    observation_end_utc=observation_end_utc,
                    provenance={
                        "szz_variant": "refined_szz_v2",
                        "required_days": observation_window_days,
                        "observation_days_elapsed": days_elapsed,
                    },
                )
            )
            continue

        labels.append(
            CommitDefectLabel(
                repository_id=commit.repository_id,
                commit_sha=sha,
                commit_timestamp_epoch=commit_epoch,
                commit_timestamp_utc=commit.author_timestamp_iso,
                label=0,
                label_status="no_bug_observed",
                confidence="proxy_negative",
                eligible_for_supervised_training=True,
                reason=(
                    f"No traced bug-fixing evidence after complete {observation_window_days}-day "
                    "observation window (proxy negative; does not prove absence of unreported defects)."
                ),
                observation_window_days=observation_window_days,
                observation_days_elapsed=days_elapsed,
                observation_end_utc=observation_end_utc,
                provenance={
                    "szz_variant": "refined_szz_v2",
                    "required_days": observation_window_days,
                    "observation_days_elapsed": days_elapsed,
                    "github_acquisition_complete": github_acquisition_complete,
                },
            )
        )

    return labels
