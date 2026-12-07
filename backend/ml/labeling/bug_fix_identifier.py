"""Bug-fixing commit identification & evidence verification for Refined SZZ."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import re
from typing import Any, Literal, Sequence

from app.services.bug_candidate import (
    EXPLICIT_BUG_LABELS,
    INVALIDATING_LABELS,
    NON_BUG_EXCLUSION_LABELS,
)
from app.services.github_service import (
    extract_fixing_issue_references,
    extract_issue_references,
)
from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.labeling.path_filters import classify_file_path

VerificationStatus = Literal["verified", "uncertain", "rejected"]
EvidenceTier = Literal["high", "medium", "low", "none"]

_COMMIT_PR_SUFFIX_RE = re.compile(r"\(#(\d+)\)")
_BUG_KEYWORD_RE = re.compile(
    r"\b(?:fix(?:e[sd]|ing)?|bug(?:fix)?|hotfix|regression|crash|patch(?:es|ed)?)\b",
    re.IGNORECASE,
)


def parse_iso_to_epoch(iso_str: str) -> int:
    """Parse an ISO-8601 timestamp (including trailing Z) to UTC Unix epoch seconds."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


@dataclass(slots=True)
class BugFixingCandidate:
    """Evaluated bug-fix commit candidate with traceable evidence provenance."""

    commit_sha: str
    commit_timestamp_epoch: int
    commit_timestamp_utc: str
    commit_message_headline: str
    verification_status: VerificationStatus
    evidence_tier: EvidenceTier
    reason: str
    evidence_sources: list[str] = field(default_factory=list)
    issue_numbers: list[int] = field(default_factory=list)
    pr_numbers: list[int] = field(default_factory=list)
    merge_commit_sha: str | None = None
    earliest_evidence_epoch: int | None = None
    earliest_evidence_source: str | None = None
    production_file_count: int = 0
    filtered_non_production_files: int = 0
    filter_categories: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _has_any_label(labels: Sequence[str], target_set: frozenset[str]) -> str | None:
    for lbl in labels:
        norm = str(lbl).strip().lower()
        if norm in target_set:
            return str(lbl)
    return None


def _summarize_commit_files(
    commit: ExtractedCommitRecord,
) -> tuple[int, int, dict[str, int]]:
    prod_count = 0
    filtered_count = 0
    categories: dict[str, int] = {}
    for cf in commit.changed_files:
        res = classify_file_path(cf.path, is_binary=cf.is_binary)
        categories[res.category] = categories.get(res.category, 0) + 1
        if res.is_excluded or cf.status == "added":
            if res.is_excluded:
                filtered_count += 1
        else:
            prod_count += 1
    return prod_count, filtered_count, categories


def identify_bug_fixing_commits(
    commits: Sequence[ExtractedCommitRecord],
    issues: Sequence[dict[str, Any]],
    pull_requests: Sequence[dict[str, Any]],
    *,
    max_fix_files: int = 25,
) -> list[BugFixingCandidate]:
    """Identify and verify bug-fixing commit candidates without silently promoting weak signals."""
    issue_by_num: dict[int, dict[str, Any]] = {}
    for iss in issues:
        if "issue_number" in iss:
            issue_by_num[int(iss["issue_number"])] = iss

    pr_by_num: dict[int, dict[str, Any]] = {}
    prs_by_merge_sha: dict[str, list[dict[str, Any]]] = {}
    for pr in pull_requests:
        if "pr_number" in pr:
            pr_by_num[int(pr["pr_number"])] = pr
        msha = pr.get("merge_commit_sha")
        if isinstance(msha, str) and len(msha) == 40 and pr.get("merged_at"):
            prs_by_merge_sha.setdefault(msha, []).append(pr)

    commit_by_sha = {c.commit_sha: c for c in commits}
    candidates: list[BugFixingCandidate] = []
    evaluated_shas: set[str] = set()

    # 1) Also inspect unmerged / unmatched provisional bug PRs so rejections are audited.
    for pr in pull_requests:
        msha = pr.get("merge_commit_sha")
        pr_num = int(pr["pr_number"])
        is_bug_pr = bool(pr.get("is_bug_candidate") or pr.get("is_bug_labeled"))
        if not is_bug_pr:
            continue
        if not pr.get("merged_at"):
            candidates.append(
                BugFixingCandidate(
                    commit_sha=msha if isinstance(msha, str) and len(msha) == 40 else "",
                    commit_timestamp_epoch=0,
                    commit_timestamp_utc="",
                    commit_message_headline=str(pr.get("title") or "")[:140],
                    verification_status="rejected",
                    evidence_tier="none",
                    reason="Provisional bug-candidate PR was never merged.",
                    evidence_sources=["github_pr_unmerged"],
                    pr_numbers=[pr_num],
                    merge_commit_sha=msha if isinstance(msha, str) else None,
                )
            )
        elif not isinstance(msha, str) or msha not in commit_by_sha:
            # Check if referenced via (#PR) in commit history before rejecting as missing SHA.
            has_msg_match = any(
                f"(#{pr_num})" in c.message for c in commits
            )
            if not has_msg_match:
                candidates.append(
                    BugFixingCandidate(
                        commit_sha=msha if isinstance(msha, str) and len(msha) == 40 else "",
                        commit_timestamp_epoch=0,
                        commit_timestamp_utc="",
                        commit_message_headline=str(pr.get("title") or "")[:140],
                        verification_status="uncertain",
                        evidence_tier="low",
                        reason="Merged bug-candidate PR commit SHA not found in extracted default-branch commit history.",
                        evidence_sources=["github_pr_missing_commit_in_history"],
                        pr_numbers=[pr_num],
                        merge_commit_sha=msha if isinstance(msha, str) else None,
                    )
                )

    # 2) Evaluate every commit in chronological/extracted order.
    for commit in commits:
        sha = commit.commit_sha
        headline = commit.message.splitlines()[0][:140] if commit.message else ""
        matched_prs: list[dict[str, Any]] = list(prs_by_merge_sha.get(sha, []))

        # Also check squash-merge `(#N)` PR references if merge_commit_sha didn't already match.
        msg_pr_nums = [int(m) for m in _COMMIT_PR_SUFFIX_RE.findall(commit.message or "")]
        seen_pr_nums = {int(p["pr_number"]) for p in matched_prs}
        for pr_num in msg_pr_nums:
            if pr_num not in seen_pr_nums and pr_num in pr_by_num:
                pr_obj = pr_by_num[pr_num]
                if pr_obj.get("merged_at"):
                    matched_prs.append(pr_obj)
                    seen_pr_nums.add(pr_num)

        # Collect issue references from commit message and matched PRs.
        commit_fixing_refs = extract_fixing_issue_references(commit.message or "")
        commit_generic_refs = extract_issue_references(commit.message or "")

        pr_fixing_refs: list[int] = []
        pr_generic_refs: list[int] = []
        for pr in matched_prs:
            pr_fixing_refs.extend(int(n) for n in pr.get("fixing_issue_references", []))
            pr_generic_refs.extend(int(n) for n in pr.get("referenced_issues", []))

        all_fixing_issue_nums = sorted(set(commit_fixing_refs) | set(pr_fixing_refs))
        all_generic_issue_nums = sorted(
            (set(commit_generic_refs) | set(pr_generic_refs)) - set(seen_pr_nums)
        )

        # Look up explicit bug issues vs non-bug/invalidated issues vs missing issues.
        verified_bug_issues: list[dict[str, Any]] = []
        excluded_bug_issues: list[tuple[int, str]] = []
        generic_bug_issues: list[dict[str, Any]] = []
        unknown_referenced_issues: list[int] = []

        for num in all_fixing_issue_nums:
            iss = issue_by_num.get(num)
            if iss is None:
                # Could be a PR number rather than an issue number.
                if num not in pr_by_num:
                    unknown_referenced_issues.append(num)
                continue
            labels = iss.get("labels") or []
            inv = _has_any_label(labels, INVALIDATING_LABELS)
            if inv:
                excluded_bug_issues.append((num, f"invalidating_issue_label:{inv}"))
            elif iss.get("is_bug_labeled"):
                verified_bug_issues.append(iss)
            elif iss.get("is_bug_candidate"):
                verified_bug_issues.append(iss)
            else:
                excluded_bug_issues.append((num, "linked_issue_lacks_bug_label"))

        for num in all_generic_issue_nums:
            if num in all_fixing_issue_nums:
                continue
            iss = issue_by_num.get(num)
            if iss and (iss.get("is_bug_labeled") or iss.get("is_bug_candidate")):
                generic_bug_issues.append(iss)

        # Classify PR evidence cleanly.
        explicit_bug_prs: list[dict[str, Any]] = []
        cue_only_bug_prs: list[dict[str, Any]] = []
        excluded_or_nonbug_prs: list[tuple[int, str]] = []

        for pr in matched_prs:
            pr_num = int(pr["pr_number"])
            pr_labels = pr.get("labels") or []
            inv = _has_any_label(pr_labels, INVALIDATING_LABELS)
            excl = _has_any_label(pr_labels, NON_BUG_EXCLUSION_LABELS)
            if inv:
                excluded_or_nonbug_prs.append((pr_num, f"invalidating_pr_label:{inv}"))
            elif pr.get("is_bug_labeled"):
                explicit_bug_prs.append(pr)
            elif excl:
                excluded_or_nonbug_prs.append((pr_num, f"non_bug_pr_label:{excl}"))
            elif pr.get("is_bug_candidate"):
                cue_only_bug_prs.append(pr)

        has_any_signal = bool(
            explicit_bug_prs
            or cue_only_bug_prs
            or verified_bug_issues
            or generic_bug_issues
            or excluded_bug_issues
            or unknown_referenced_issues
            or _BUG_KEYWORD_RE.search(commit.message or "")
        )
        if not has_any_signal:
            continue

        # Skip pure non-bug PRs (e.g. docs/feature) that merely triggered a generic commit keyword like "fix typo".
        if (
            not explicit_bug_prs
            and not cue_only_bug_prs
            and not verified_bug_issues
            and not generic_bug_issues
            and not unknown_referenced_issues
            and not excluded_bug_issues
            and excluded_or_nonbug_prs
        ):
            pr_num, excl_reason = excluded_or_nonbug_prs[0]
            candidates.append(
                BugFixingCandidate(
                    commit_sha=sha,
                    commit_timestamp_epoch=commit.author_timestamp_epoch,
                    commit_timestamp_utc=commit.author_timestamp_iso,
                    commit_message_headline=headline,
                    verification_status="rejected",
                    evidence_tier="none",
                    reason=f"Commit keyword suppressed by explicit non-bug PR classification ({excl_reason}).",
                    evidence_sources=["commit_message_keyword", excl_reason],
                    pr_numbers=sorted(seen_pr_nums),
                    merge_commit_sha=sha if sha in prs_by_merge_sha else None,
                )
            )
            evaluated_shas.add(sha)
            continue

        prod_count, filtered_count, categories = _summarize_commit_files(commit)
        evidence_sources: list[str] = []
        linked_issue_nums = sorted(
            {int(i["issue_number"]) for i in (verified_bug_issues + generic_bug_issues)}
            | {n for n, _ in excluded_bug_issues}
            | set(unknown_referenced_issues)
        )

        # Compute earliest causal evidence timestamp (linked issues first, else PR creation).
        issue_epochs = [
            parse_iso_to_epoch(str(i["created_at"]))
            for i in verified_bug_issues
            if i.get("created_at")
        ]
        if issue_epochs:
            earliest_evidence_epoch = min(issue_epochs)
            earliest_evidence_source = "linked_bug_issue_created_at"
        else:
            pr_epochs = [
                parse_iso_to_epoch(str(p["created_at"]))
                for p in (explicit_bug_prs + cue_only_bug_prs)
                if p.get("created_at")
            ]
            earliest_evidence_epoch = min(pr_epochs) if pr_epochs else None
            earliest_evidence_source = "linked_bug_pr_created_at" if pr_epochs else None

        # Decide verification_status + tier strictly.
        if explicit_bug_prs or verified_bug_issues:
            if explicit_bug_prs:
                evidence_sources.append("merged_pr_explicit_bug_label")
            if verified_bug_issues:
                evidence_sources.append("explicit_fixing_ref_to_bug_issue")
            if commit.parent_shas == []:
                status: VerificationStatus = "rejected"
                tier: EvidenceTier = "none"
                reason = "Root commit has no parent commit for diff/blame tracing."
            elif prod_count == 0:
                status = "rejected"
                tier = "none"
                reason = (
                    "Fix modifies zero trace-eligible production source files "
                    f"(filtered categories: {categories})."
                )
            elif prod_count > max_fix_files:
                status = "rejected"
                tier = "none"
                reason=(
                    f"Oversized/tangled commit modifies {prod_count} production files "
                    f"(exceeds max_fix_files={max_fix_files})."
                )
            else:
                status = "verified"
                tier = "high"
                reason = "Verified bug-fixing commit backed by explicit bug-labeled PR and/or fixing bug-issue reference."

        elif cue_only_bug_prs:
            evidence_sources.append("merged_pr_title_bug_cue")
            if not commit.parent_shas:
                status = "rejected"
                tier = "none"
                reason = "Root commit has no parent commit for diff/blame tracing."
            elif prod_count == 0:
                status = "rejected"
                tier = "none"
                reason = f"PR title-cue bug fix modifies zero trace-eligible production files ({categories})."
            elif prod_count > max_fix_files:
                status = "rejected"
                tier = "none"
                reason = f"Oversized PR title-cue fix modifies {prod_count} production files (> {max_fix_files})."
            else:
                status = "verified"
                tier = "medium"
                reason = "Merged PR has provisional title bug/regression signal without non-bug exclusion labels."

        elif generic_bug_issues:
            evidence_sources.append("non_fixing_generic_bug_issue_reference")
            status = "uncertain"
            tier = "low"
            reason = (
                "Generic mention of bug issue without explicit fixing verb or PR bug label; "
                "not silently promoted to confirmed fix."
            )

        elif excluded_bug_issues:
            status = "rejected"
            tier = "none"
            evidence_sources.append(excluded_bug_issues[0][1])
            reason = f"Referenced issue rejected as verified bug proof: {excluded_bug_issues[0][1]}."

        else:
            # Commit-message keyword alone (e.g. 'fix ...') or reference to missing issue metadata
            evidence_sources.append("commit_message_keyword_only")
            if unknown_referenced_issues:
                evidence_sources.append("unverified_issue_reference")
            status = "uncertain"
            tier = "low"
            reason = (
                "Commit message contains fix/bug keyword or unverified reference without "
                "confirmed GitHub bug-label provenance."
            )

        evaluated_shas.add(sha)
        candidates.append(
            BugFixingCandidate(
                commit_sha=sha,
                commit_timestamp_epoch=commit.author_timestamp_epoch,
                commit_timestamp_utc=commit.author_timestamp_iso,
                commit_message_headline=headline,
                verification_status=status,
                evidence_tier=tier,
                reason=reason,
                evidence_sources=evidence_sources,
                issue_numbers=linked_issue_nums,
                pr_numbers=sorted(seen_pr_nums),
                merge_commit_sha=sha if sha in prs_by_merge_sha else None,
                earliest_evidence_epoch=earliest_evidence_epoch,
                earliest_evidence_source=earliest_evidence_source,
                production_file_count=prod_count,
                filtered_non_production_files=filtered_count,
                filter_categories=categories,
            )
        )

    return candidates
