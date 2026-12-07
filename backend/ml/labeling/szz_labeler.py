from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Literal
from app.services.github_service import extract_fixing_issue_references
from ml.datasets.git_extractor import ExtractedCommitRecord

SzzLabel = Literal[1, 0, "unknown"]
LabelConfidence = Literal["high", "medium", "proxy_negative", "none"]

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

_DOC_EXTENSIONS = frozenset({".md", ".rst", ".txt", ".adoc"})
_TEST_SUFFIXES = (
    ".test.ts",
    ".test.tsx",
    ".test.js",
    ".test.jsx",
    ".spec.ts",
    ".spec.tsx",
    ".spec.js",
    ".spec.jsx",
    "_test.py",
    "_test.go",
)

SZZ_KNOWN_LIMITATIONS = [
    "Addition-only bug fixes (where no existing source line is deleted or modified) cannot be traced via line-level git blame.",
    "Tangled commits mixing bug fixes with unrelated refactorings can introduce false-positive blame links.",
    "Silent bug fixes without issue references or bug labels are missed and may bias proxy negative (0) labels.",
    "Commits lacking a complete 180-day observation window are marked 'unknown' rather than clean.",
]


@dataclass(slots=True)
class BugIssueReference:
    issue_number: int
    created_at_epoch: int
    is_bug_labeled: bool = True


@dataclass(slots=True)
class SzzCommitLabel:
    repository_id: str
    commit_sha: str
    commit_timestamp_epoch: int
    label: SzzLabel
    label_status: str
    confidence: LabelConfidence
    reason: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SzzRunSummary:
    total_commits: int
    positive_count: int
    negative_count: int
    unknown_count: int
    bug_fix_anchors_found: int
    skipped_tangled_fixes: int
    addition_only_untraced_hunks: int
    rejected_chronology_candidates: int
    limitations: list[str]


def parse_iso_to_epoch(iso_str: str) -> int:
    """Parse an ISO-8601 timestamp (including trailing Z) to UTC Unix epoch seconds."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def is_non_production_path(file_path: str) -> bool:
    """Return True if path is reliably documentation or test-only code."""
    normalized = file_path.replace("\\", "/").strip()
    lower = normalized.lower()
    parts = [p for p in lower.split("/") if p]
    name = parts[-1] if parts else lower

    if any(seg in {"docs", "doc", "documentation"} for seg in parts[:-1]):
        return True
    if Path(name).suffix in _DOC_EXTENSIONS:
        return True
    if name.startswith(("readme", "changelog", "license", "contributing")):
        return True

    if any(seg in {"tests", "test", "__tests__", "spec", "specs"} for seg in parts[:-1]):
        return True
    if name.startswith("test_") or name.endswith(_TEST_SUFFIXES):
        return True

    return False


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


def _extract_modified_old_line_ranges(
    repo_dir: Path,
    parent_sha: str,
    fix_sha: str,
    file_path: str,
) -> tuple[list[tuple[int, int]], int]:
    """Return ([(start, end), ...], addition_only_hunk_count) ignoring whitespace-only changes."""
    diff_out = _run_git_raw(
        [
            "diff",
            "-U0",
            "-w",
            "--ignore-blank-lines",
            parent_sha,
            fix_sha,
            "--",
            file_path,
        ],
        cwd=repo_dir,
    )
    ranges: list[tuple[int, int]] = []
    addition_only = 0

    for line in diff_out.splitlines():
        match = _HUNK_HEADER_RE.match(line)
        if not match:
            continue
        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        if old_count <= 0:
            addition_only += 1
            continue
        old_end = old_start + old_count - 1
        ranges.append((old_start, old_end))

    return ranges, addition_only


def _blame_old_range(
    repo_dir: Path,
    parent_sha: str,
    file_path: str,
    start_line: int,
    end_line: int,
) -> dict[str, int]:
    """Run git blame on parent_sha and return {candidate_sha: blamed_line_count}."""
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
        if re.match(r"^[0-9a-f]{40}\s+\d+\s+\d+", line):
            sha = line.split()[0]
            counts[sha] = counts.get(sha, 0) + 1
    return counts


def run_refined_szz_labeling(
    repo_dir: Path,
    commits: list[ExtractedCommitRecord],
    bug_issues: dict[int, BugIssueReference],
    *,
    snapshot_epoch: int | None = None,
    observation_window_days: int = 180,
    issue_tracking_verified: bool = True,
    max_fix_files: int = 25,
) -> tuple[list[SzzCommitLabel], SzzRunSummary]:
    """Identify bug-inducing commits via Refined SZZ and classify 1 / 0 / unknown."""
    if snapshot_epoch is None:
        snapshot_epoch = int(datetime.now(timezone.utc).timestamp())

    commit_by_sha = {c.commit_sha: c for c in commits}
    window_seconds = observation_window_days * 86400

    # Track positive evidence per candidate commit SHA
    positive_evidence: dict[str, dict[str, Any]] = {}
    tangled_fix_shas: set[str] = set()
    bug_fix_anchors_found = 0
    skipped_tangled_fixes = 0
    addition_only_untraced = 0
    rejected_chronology = 0

    for commit in commits:
        if not commit.parent_shas:
            continue

        referenced_nums = extract_fixing_issue_references(commit.message)
        matched_issues = [
            bug_issues[num]
            for num in referenced_nums
            if num in bug_issues and bug_issues[num].is_bug_labeled
        ]
        if not matched_issues:
            continue

        bug_fix_anchors_found += 1
        production_files = [
            cf
            for cf in commit.changed_files
            if not cf.is_binary
            and cf.status in ("modified", "deleted", "renamed")
            and not is_non_production_path(cf.path)
        ]

        if len(production_files) > max_fix_files:
            skipped_tangled_fixes += 1
            tangled_fix_shas.add(commit.commit_sha)
            continue

        parent_sha = commit.parent_shas[0]
        earliest_issue_created = min(iss.created_at_epoch for iss in matched_issues)
        fix_epoch = commit.author_timestamp_epoch

        fix_candidates: dict[str, dict[str, Any]] = {}

        for cf in production_files:
            target_path_in_parent = cf.previous_path if cf.status == "renamed" and cf.previous_path else cf.path
            ranges, add_only = _extract_modified_old_line_ranges(
                repo_dir, parent_sha, commit.commit_sha, cf.path
            )
            addition_only_untraced += add_only

            for start_l, end_l in ranges:
                blamed = _blame_old_range(
                    repo_dir, parent_sha, target_path_in_parent, start_l, end_l
                )
                for cand_sha, line_count in blamed.items():
                    cand_commit = commit_by_sha.get(cand_sha)
                    if cand_commit is None:
                        continue
                    cand_epoch = cand_commit.author_timestamp_epoch

                    # Chronological validation: inducing < issue_created <= fix
                    if not (cand_epoch < earliest_issue_created <= fix_epoch):
                        rejected_chronology += 1
                        continue

                    entry = fix_candidates.setdefault(
                        cand_sha,
                        {"files": set(), "lines": 0},
                    )
                    entry["files"].add(target_path_in_parent)
                    entry["lines"] += line_count

        cand_count_for_fix = len(fix_candidates)
        is_focused_fix = len(production_files) <= 3 and cand_count_for_fix <= 2

        for cand_sha, info in fix_candidates.items():
            agg = positive_evidence.setdefault(
                cand_sha,
                {
                    "fixing_commits": [],
                    "issue_numbers": set(),
                    "blamed_files": set(),
                    "blamed_line_count": 0,
                    "focused_hits": 0,
                },
            )
            agg["fixing_commits"].append(commit.commit_sha)
            agg["issue_numbers"].update(iss.issue_number for iss in matched_issues)
            agg["blamed_files"].update(info["files"])
            agg["blamed_line_count"] += info["lines"]
            if is_focused_fix:
                agg["focused_hits"] += 1

    labels: list[SzzCommitLabel] = []
    pos_count = 0
    neg_count = 0
    unk_count = 0

    for commit in commits:
        sha = commit.commit_sha
        age_seconds = snapshot_epoch - commit.author_timestamp_epoch

        if sha in positive_evidence:
            ev = positive_evidence[sha]
            confidence: LabelConfidence = "high" if ev["focused_hits"] > 0 else "medium"
            labels.append(
                SzzCommitLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    label=1,
                    label_status="supported_bug_inducing",
                    confidence=confidence,
                    reason="Traced via Refined SZZ from verified issue-linked bug-fix commit.",
                    provenance={
                        "szz_variant": "refined_szz_v1",
                        "fixing_commit_shas": sorted(set(ev["fixing_commits"])),
                        "issue_numbers": sorted(ev["issue_numbers"]),
                        "blamed_files": sorted(ev["blamed_files"]),
                        "blamed_line_count": ev["blamed_line_count"],
                    },
                )
            )
            pos_count += 1
        elif sha in tangled_fix_shas:
            labels.append(
                SzzCommitLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    label="unknown",
                    label_status="insufficient_evidence",
                    confidence="none",
                    reason="Excluded oversized/tangled fix commit from automatic negative labeling.",
                    provenance={"szz_variant": "refined_szz_v1", "tangled_fix_skipped": True},
                )
            )
            unk_count += 1
        elif not issue_tracking_verified:
            labels.append(
                SzzCommitLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    label="unknown",
                    label_status="insufficient_evidence",
                    confidence="none",
                    reason="Repository issue tracking not verified; cannot assign proxy negative label.",
                    provenance={"szz_variant": "refined_szz_v1"},
                )
            )
            unk_count += 1
        elif age_seconds < window_seconds:
            labels.append(
                SzzCommitLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    label="unknown",
                    label_status="insufficient_evidence",
                    confidence="none",
                    reason=(
                        f"Incomplete observation window (< {observation_window_days} days); "
                        "right-censored commit excluded from negative labeling."
                    ),
                    provenance={
                        "szz_variant": "refined_szz_v1",
                        "observation_days_elapsed": round(age_seconds / 86400, 1),
                        "required_days": observation_window_days,
                    },
                )
            )
            unk_count += 1
        else:
            labels.append(
                SzzCommitLabel(
                    repository_id=commit.repository_id,
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    label=0,
                    label_status="no_bug_observed",
                    confidence="proxy_negative",
                    reason=(
                        f"No bug-fix trace observed after complete {observation_window_days}-day "
                        "window in issue-verified repository."
                    ),
                    provenance={
                        "szz_variant": "refined_szz_v1",
                        "observation_days_elapsed": round(age_seconds / 86400, 1),
                        "required_days": observation_window_days,
                    },
                )
            )
            neg_count += 1

    summary = SzzRunSummary(
        total_commits=len(commits),
        positive_count=pos_count,
        negative_count=neg_count,
        unknown_count=unk_count,
        bug_fix_anchors_found=bug_fix_anchors_found,
        skipped_tangled_fixes=skipped_tangled_fixes,
        addition_only_untraced_hunks=addition_only_untraced,
        rejected_chronology_candidates=rejected_chronology,
        limitations=list(SZZ_KNOWN_LIMITATIONS),
    )
    return labels, summary


def save_szz_labels_jsonl(labels: list[SzzCommitLabel], output_path: Path) -> Path:
    """Persist SZZ labels and provenance to JSONL."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for item in labels:
            handle.write(json.dumps(item.to_dict()) + "\n")
    return output_path
