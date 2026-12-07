"""Line-level Refined SZZ tracing over verified bug-fixing commits."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
from typing import Any, Literal, Sequence

from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.labeling.bug_fix_identifier import BugFixingCandidate
from ml.labeling.path_filters import classify_file_path, inspect_hunk_change_nature

SzzTraceStatus = Literal[
    "accepted",
    "uncertain",
    "rejected_chronology",
    "rejected_filtered",
]
TraceConfidence = Literal["high", "medium", "low", "none"]

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_BLAME_HEADER_RE = re.compile(r"^([0-9a-f]{40})\s+\d+\s+\d+")


@dataclass(slots=True)
class SzzTraceRecord:
    """Provenance record tracing a fixing commit hunk back to an earlier candidate commit."""

    fixing_commit_sha: str
    fixing_commit_timestamp_epoch: int
    candidate_commit_sha: str | None
    candidate_commit_timestamp_epoch: int | None
    file_path: str
    previous_path: str | None
    file_status: str
    line_ranges: list[list[int]]
    blamed_line_count: int
    addition_only_hunks: int
    szz_status: SzzTraceStatus
    confidence: TraceConfidence
    reason: str
    filter_category: str = "production_code"
    issue_numbers: list[int] = field(default_factory=list)
    pr_numbers: list[int] = field(default_factory=list)
    earliest_evidence_epoch: int | None = None
    is_merge_fix: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SzzTracingStats:
    verified_fixes_processed: int = 0
    verified_fixes_with_accepted_traces: int = 0
    verified_fixes_addition_only_or_untraced: int = 0
    total_traces_emitted: int = 0
    accepted_traces: int = 0
    uncertain_traces: int = 0
    rejected_chronology_traces: int = 0
    rejected_filtered_traces: int = 0
    addition_only_hunks_total: int = 0
    unique_blamed_candidate_commits: int = 0
    filter_counts: dict[str, int] = field(default_factory=dict)


def _run_git_raw(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout


def _extract_old_line_ranges(diff_text: str) -> tuple[list[tuple[int, int]], int]:
    ranges: list[tuple[int, int]] = []
    addition_only = 0
    for line in diff_text.splitlines():
        match = _HUNK_HEADER_RE.match(line)
        if not match:
            continue
        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        if old_count <= 0:
            addition_only += 1
            continue
        ranges.append((old_start, old_start + old_count - 1))
    return ranges, addition_only


def _count_diff_changed_lines(diff_text: str) -> int:
    count = 0
    for line in diff_text.splitlines():
        if (line.startswith("+") or line.startswith("-")) and not (
            line.startswith("+++") or line.startswith("---")
        ):
            count += 1
    return count


def _blame_old_range(
    repo_dir: Path,
    parent_sha: str,
    file_path: str,
    start_line: int,
    end_line: int,
) -> dict[str, int]:
    """Run git blame on parent_sha with whitespace and copy/move tracking."""
    blame_out = _run_git_raw(
        [
            "blame",
            "--line-porcelain",
            "-w",
            "-M",
            "-C",
            "-L",
            f"{start_line},{end_line}",
            parent_sha,
            "--",
            file_path,
        ],
        cwd=repo_dir,
    )
    counts: dict[str, int] = {}
    for line in blame_out.splitlines():
        m = _BLAME_HEADER_RE.match(line)
        if m:
            sha = m.group(1)
            counts[sha] = counts.get(sha, 0) + 1
    return counts


def _epoch_to_utc(epoch: int | None) -> str | None:
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


def trace_bug_fixing_commits(
    repo_dir: Path,
    commits: Sequence[ExtractedCommitRecord],
    fixing_candidates: Sequence[BugFixingCandidate],
    *,
    max_changed_lines_per_fix: int = 800,
    max_candidates_for_confident_blame: int = 5,
) -> tuple[list[SzzTraceRecord], SzzTracingStats]:
    """Execute line-level Refined SZZ tracing on verified bug-fixing commits."""
    commit_by_sha = {c.commit_sha: c for c in commits}
    verified_fixes = [
        fc for fc in fixing_candidates if fc.verification_status == "verified"
    ]

    traces: list[SzzTraceRecord] = []
    stats = SzzTracingStats(verified_fixes_processed=len(verified_fixes))
    accepted_candidate_shas: set[str] = set()

    def _bump_filter(category: str) -> None:
        stats.filter_counts[category] = stats.filter_counts.get(category, 0) + 1

    for fix_cand in verified_fixes:
        fix_commit = commit_by_sha.get(fix_cand.commit_sha)
        if fix_commit is None or not fix_commit.parent_shas:
            continue

        parent_sha = fix_commit.parent_shas[0]
        is_merge_fix = len(fix_commit.parent_shas) > 1
        fix_epoch = fix_commit.author_timestamp_epoch

        eligible_diffs: list[dict[str, Any]] = []
        total_fix_changed_lines = 0

        for cf in fix_commit.changed_files:
            path_eval = classify_file_path(cf.path, is_binary=cf.is_binary)
            if path_eval.is_excluded:
                _bump_filter(path_eval.category)
                stats.rejected_filtered_traces += 1
                traces.append(
                    SzzTraceRecord(
                        fixing_commit_sha=fix_commit.commit_sha,
                        fixing_commit_timestamp_epoch=fix_epoch,
                        candidate_commit_sha=None,
                        candidate_commit_timestamp_epoch=None,
                        file_path=cf.path,
                        previous_path=cf.previous_path,
                        file_status=cf.status,
                        line_ranges=[],
                        blamed_line_count=0,
                        addition_only_hunks=0,
                        szz_status="rejected_filtered",
                        confidence="none",
                        reason=path_eval.reason,
                        filter_category=path_eval.category,
                        issue_numbers=list(fix_cand.issue_numbers),
                        pr_numbers=list(fix_cand.pr_numbers),
                        earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                        is_merge_fix=is_merge_fix,
                    )
                )
                continue

            if cf.status == "added":
                _bump_filter("new_file_added")
                stats.rejected_filtered_traces += 1
                traces.append(
                    SzzTraceRecord(
                        fixing_commit_sha=fix_commit.commit_sha,
                        fixing_commit_timestamp_epoch=fix_epoch,
                        candidate_commit_sha=None,
                        candidate_commit_timestamp_epoch=None,
                        file_path=cf.path,
                        previous_path=cf.previous_path,
                        file_status=cf.status,
                        line_ranges=[],
                        blamed_line_count=0,
                        addition_only_hunks=0,
                        szz_status="rejected_filtered",
                        confidence="none",
                        reason="Newly added file in fix commit has no prior lines to blame.",
                        filter_category="new_file_added",
                        issue_numbers=list(fix_cand.issue_numbers),
                        pr_numbers=list(fix_cand.pr_numbers),
                        earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                        is_merge_fix=is_merge_fix,
                    )
                )
                continue

            diff_args_suffix = (
                [parent_sha, fix_commit.commit_sha, "--", cf.previous_path, cf.path]
                if cf.status == "renamed" and cf.previous_path
                else [parent_sha, fix_commit.commit_sha, "--", cf.path]
            )
            raw_diff = _run_git_raw(["diff", "-U0", "-M", *diff_args_suffix], cwd=repo_dir)
            ws_diff = _run_git_raw(
                ["diff", "-U0", "-M", "-w", "--ignore-blank-lines", *diff_args_suffix],
                cwd=repo_dir,
            )

            is_cosmetic, nature = inspect_hunk_change_nature(raw_diff, ws_diff)
            if is_cosmetic:
                _bump_filter(nature)
                stats.rejected_filtered_traces += 1
                traces.append(
                    SzzTraceRecord(
                        fixing_commit_sha=fix_commit.commit_sha,
                        fixing_commit_timestamp_epoch=fix_epoch,
                        candidate_commit_sha=None,
                        candidate_commit_timestamp_epoch=None,
                        file_path=cf.path,
                        previous_path=cf.previous_path,
                        file_status=cf.status,
                        line_ranges=[],
                        blamed_line_count=0,
                        addition_only_hunks=0,
                        szz_status="rejected_filtered",
                        confidence="none",
                        reason=f"Filtered non-functional code diff ({nature}).",
                        filter_category=nature,
                        issue_numbers=list(fix_cand.issue_numbers),
                        pr_numbers=list(fix_cand.pr_numbers),
                        earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                        is_merge_fix=is_merge_fix,
                    )
                )
                continue

            ranges, add_only = _extract_old_line_ranges(ws_diff)
            stats.addition_only_hunks_total += add_only
            total_fix_changed_lines += _count_diff_changed_lines(ws_diff)

            if not ranges:
                _bump_filter("addition_only_fix")
                stats.uncertain_traces += 1
                traces.append(
                    SzzTraceRecord(
                        fixing_commit_sha=fix_commit.commit_sha,
                        fixing_commit_timestamp_epoch=fix_epoch,
                        candidate_commit_sha=None,
                        candidate_commit_timestamp_epoch=None,
                        file_path=cf.path,
                        previous_path=cf.previous_path,
                        file_status=cf.status,
                        line_ranges=[],
                        blamed_line_count=0,
                        addition_only_hunks=add_only,
                        szz_status="uncertain",
                        confidence="none",
                        reason="Addition-only diff hunks deleted/modified zero pre-existing lines (cannot trace via git blame).",
                        filter_category="addition_only_fix",
                        issue_numbers=list(fix_cand.issue_numbers),
                        pr_numbers=list(fix_cand.pr_numbers),
                        earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                        is_merge_fix=is_merge_fix,
                    )
                )
                continue

            blame_path = (
                cf.previous_path
                if cf.status == "renamed" and cf.previous_path
                else cf.path
            )
            eligible_diffs.append(
                {
                    "cf": cf,
                    "blame_path": blame_path,
                    "ranges": ranges,
                    "add_only": add_only,
                }
            )

        if not eligible_diffs:
            stats.verified_fixes_addition_only_or_untraced += 1
            continue

        # Bulk / mechanical sweep guard across production diffs in this fix.
        if total_fix_changed_lines > max_changed_lines_per_fix:
            _bump_filter("bulk_mechanical_change")
            stats.uncertain_traces += len(eligible_diffs)
            stats.verified_fixes_addition_only_or_untraced += 1
            for item in eligible_diffs:
                cf = item["cf"]
                traces.append(
                    SzzTraceRecord(
                        fixing_commit_sha=fix_commit.commit_sha,
                        fixing_commit_timestamp_epoch=fix_epoch,
                        candidate_commit_sha=None,
                        candidate_commit_timestamp_epoch=None,
                        file_path=cf.path,
                        previous_path=cf.previous_path,
                        file_status=cf.status,
                        line_ranges=[[s, e] for s, e in item["ranges"]],
                        blamed_line_count=0,
                        addition_only_hunks=item["add_only"],
                        szz_status="uncertain",
                        confidence="low",
                        reason=(
                            f"Fix diff changed {total_fix_changed_lines} lines (> {max_changed_lines_per_fix}); "
                            "excluded as potential bulk/mechanical change."
                        ),
                        filter_category="bulk_mechanical_change",
                        issue_numbers=list(fix_cand.issue_numbers),
                        pr_numbers=list(fix_cand.pr_numbers),
                        earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                        is_merge_fix=is_merge_fix,
                    )
                )
            continue

        # Collect per-file/per-candidate blame hits for this fix so we can gauge attribution focus.
        raw_hits: list[dict[str, Any]] = []
        distinct_valid_candidates: set[str] = set()

        for item in eligible_diffs:
            cf = item["cf"]
            blame_path = item["blame_path"]
            per_cand_lines: dict[str, int] = {}
            for start_l, end_l in item["ranges"]:
                blamed = _blame_old_range(repo_dir, parent_sha, blame_path, start_l, end_l)
                for c_sha, count in blamed.items():
                    per_cand_lines[c_sha] = per_cand_lines.get(c_sha, 0) + count

            for cand_sha, line_count in per_cand_lines.items():
                cand_commit = commit_by_sha.get(cand_sha)
                if cand_commit is None:
                    stats.uncertain_traces += 1
                    _bump_filter("missing_candidate_history")
                    traces.append(
                        SzzTraceRecord(
                            fixing_commit_sha=fix_commit.commit_sha,
                            fixing_commit_timestamp_epoch=fix_epoch,
                            candidate_commit_sha=cand_sha,
                            candidate_commit_timestamp_epoch=None,
                            file_path=cf.path,
                            previous_path=cf.previous_path,
                            file_status=cf.status,
                            line_ranges=[[s, e] for s, e in item["ranges"]],
                            blamed_line_count=line_count,
                            addition_only_hunks=item["add_only"],
                            szz_status="uncertain",
                            confidence="none",
                            reason="Blamed commit SHA not present in extracted repository commit dataset.",
                            filter_category="missing_candidate_history",
                            issue_numbers=list(fix_cand.issue_numbers),
                            pr_numbers=list(fix_cand.pr_numbers),
                            earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                            is_merge_fix=is_merge_fix,
                        )
                    )
                    continue

                cand_epoch = cand_commit.author_timestamp_epoch
                if cand_epoch >= fix_epoch:
                    stats.rejected_chronology_traces += 1
                    traces.append(
                        SzzTraceRecord(
                            fixing_commit_sha=fix_commit.commit_sha,
                            fixing_commit_timestamp_epoch=fix_epoch,
                            candidate_commit_sha=cand_sha,
                            candidate_commit_timestamp_epoch=cand_epoch,
                            file_path=cf.path,
                            previous_path=cf.previous_path,
                            file_status=cf.status,
                            line_ranges=[[s, e] for s, e in item["ranges"]],
                            blamed_line_count=line_count,
                            addition_only_hunks=item["add_only"],
                            szz_status="rejected_chronology",
                            confidence="none",
                            reason=(
                                "Chronological violation: blamed commit timestamp "
                                f"({_epoch_to_utc(cand_epoch)}) is not strictly before fixing commit ({_epoch_to_utc(fix_epoch)})."
                            ),
                            filter_category="chronological_violation",
                            issue_numbers=list(fix_cand.issue_numbers),
                            pr_numbers=list(fix_cand.pr_numbers),
                            earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                            is_merge_fix=is_merge_fix,
                        )
                    )
                    continue

                if (
                    fix_cand.earliest_evidence_epoch is not None
                    and cand_epoch >= fix_cand.earliest_evidence_epoch
                ):
                    stats.rejected_chronology_traces += 1
                    traces.append(
                        SzzTraceRecord(
                            fixing_commit_sha=fix_commit.commit_sha,
                            fixing_commit_timestamp_epoch=fix_epoch,
                            candidate_commit_sha=cand_sha,
                            candidate_commit_timestamp_epoch=cand_epoch,
                            file_path=cf.path,
                            previous_path=cf.previous_path,
                            file_status=cf.status,
                            line_ranges=[[s, e] for s, e in item["ranges"]],
                            blamed_line_count=line_count,
                            addition_only_hunks=item["add_only"],
                            szz_status="rejected_chronology",
                            confidence="none",
                            reason=(
                                f"Chronological violation: blamed commit ({_epoch_to_utc(cand_epoch)}) "
                                f"occurred after {fix_cand.earliest_evidence_source or 'linked_evidence'} "
                                f"({_epoch_to_utc(fix_cand.earliest_evidence_epoch)})."
                            ),
                            filter_category="chronological_violation",
                            issue_numbers=list(fix_cand.issue_numbers),
                            pr_numbers=list(fix_cand.pr_numbers),
                            earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                            is_merge_fix=is_merge_fix,
                        )
                    )
                    continue

                distinct_valid_candidates.add(cand_sha)
                raw_hits.append(
                    {
                        "cf": cf,
                        "ranges": [[s, e] for s, e in item["ranges"]],
                        "add_only": item["add_only"],
                        "cand_sha": cand_sha,
                        "cand_epoch": cand_epoch,
                        "line_count": line_count,
                    }
                )

        if not raw_hits:
            stats.verified_fixes_addition_only_or_untraced += 1
            continue

        num_cands = len(distinct_valid_candidates)
        is_focused = len(eligible_diffs) <= 3 and num_cands <= 2
        if num_cands > max_candidates_for_confident_blame:
            trace_status: SzzTraceStatus = "uncertain"
            trace_conf: TraceConfidence = "low"
            trace_reason = (
                f"Ambiguous SZZ attribution: fix blamed {num_cands} distinct candidate commits "
                f"(> max_candidates_for_confident_blame={max_candidates_for_confident_blame})."
            )
            _bump_filter("ambiguous_multi_candidate_blame")
        elif fix_cand.evidence_tier == "high" and is_focused:
            trace_status = "accepted"
            trace_conf = "high"
            trace_reason = "Accepted high-confidence SZZ trace: focused verified bug fix blaming <= 2 candidates."
            stats.verified_fixes_with_accepted_traces += 1
        else:
            trace_status = "accepted"
            trace_conf = "medium"
            trace_reason = (
                f"Accepted medium-confidence SZZ trace ({fix_cand.evidence_tier} fix evidence, "
                f"{num_cands} candidate commit(s) blamed)."
            )
            stats.verified_fixes_with_accepted_traces += 1

        for hit in raw_hits:
            cf = hit["cf"]
            if trace_status == "accepted":
                stats.accepted_traces += 1
                accepted_candidate_shas.add(hit["cand_sha"])
            else:
                stats.uncertain_traces += 1

            traces.append(
                SzzTraceRecord(
                    fixing_commit_sha=fix_commit.commit_sha,
                    fixing_commit_timestamp_epoch=fix_epoch,
                    candidate_commit_sha=hit["cand_sha"],
                    candidate_commit_timestamp_epoch=hit["cand_epoch"],
                    file_path=cf.path,
                    previous_path=cf.previous_path,
                    file_status=cf.status,
                    line_ranges=hit["ranges"],
                    blamed_line_count=hit["line_count"],
                    addition_only_hunks=hit["add_only"],
                    szz_status=trace_status,
                    confidence=trace_conf,
                    reason=trace_reason,
                    filter_category="production_code",
                    issue_numbers=list(fix_cand.issue_numbers),
                    pr_numbers=list(fix_cand.pr_numbers),
                    earliest_evidence_epoch=fix_cand.earliest_evidence_epoch,
                    is_merge_fix=is_merge_fix,
                )
            )

    stats.total_traces_emitted = len(traces)
    stats.unique_blamed_candidate_commits = len(accepted_candidate_shas)
    return traces, stats
