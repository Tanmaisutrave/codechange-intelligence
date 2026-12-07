"""Transparent provisional bug-candidate classification for GitHub issues and PRs.

This module intentionally avoids heuristic over-claiming:
- Explicit bug/defect/regression labels identify provisional bug candidates.
- Feature, enhancement, documentation, question, chore, and maintenance labels
  explicitly exclude keyword-only classification.
- Invalidating labels (e.g., ``invalid``, ``not a bug``, ``duplicate``, ``wontfix``)
  prevent treating an item as a bug-fix candidate even if a bug label was once added.
- A ``closed`` state is never treated as evidence of a bug.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any, Sequence


EXPLICIT_BUG_LABELS: frozenset[str] = frozenset(
    {
        "bug",
        "defect",
        "type: bug",
        "type:bug",
        "kind/bug",
        "bugfix",
        "confirmed bug",
        "regression",
        "type: regression",
        "type:regression",
        "kind/regression",
    }
)

INVALIDATING_LABELS: frozenset[str] = frozenset(
    {
        "invalid",
        "duplicate",
        "wontfix",
        "won't fix",
        "not a bug",
        "not-a-bug",
        "by design",
    }
)

NON_BUG_EXCLUSION_LABELS: frozenset[str] = frozenset(
    {
        "enhancement",
        "feature",
        "feature request",
        "type: feature",
        "type:feature",
        "type: enhancement",
        "kind/feature",
        "documentation",
        "docs",
        "type: docs",
        "question",
        "discussion",
        "support",
        "chore",
        "maintenance",
        "dependencies",
        "ci",
        "refactor",
        "answered",
    }
)

_BUG_LABEL_SEGMENT_RE = re.compile(
    r"(?:^|[:/\s_-])(bug|bugfix|defect|regression)(?:$|[:/\s_-])",
    re.IGNORECASE,
)
_TITLE_BUG_SIGNAL_RE = re.compile(
    r"(?:^\s*\[(?:bug|regression)\]|^\s*(?:bug|regression)\s*:|\bregression\b)",
    re.IGNORECASE,
)


@dataclass(slots=True, frozen=True)
class BugCandidateAssessment:
    """Result of provisional bug-candidate evaluation preserving original evidence."""

    is_bug_labeled: bool
    is_bug_candidate: bool
    bug_candidate_status: str
    bug_candidate_reason: str
    matched_signals: list[str]
    original_labels: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def is_bug_label_present(
    labels: Sequence[str], bug_labels: frozenset[str] | None = None
) -> bool:
    """Return True if any label matches known explicit bug/regression labels."""
    candidates = bug_labels or EXPLICIT_BUG_LABELS
    for label in labels:
        normalized = label.strip().lower()
        if not normalized:
            continue
        if normalized in candidates or _BUG_LABEL_SEGMENT_RE.search(normalized):
            if normalized not in INVALIDATING_LABELS:
                return True
    return False


def classify_bug_candidate(
    labels: Sequence[str],
    title: str = "",
    body: str = "",
    state: str = "open",
) -> BugCandidateAssessment:
    """Classify an issue or PR as a provisional bug candidate with explicit rationale."""
    original_labels = [str(lbl) for lbl in labels if str(lbl).strip()]
    normalized_pairs = [(lbl, lbl.strip().lower()) for lbl in original_labels]

    invalidating = [
        raw for raw, norm in normalized_pairs if norm in INVALIDATING_LABELS
    ]
    explicit_bug_matches = [
        raw
        for raw, norm in normalized_pairs
        if (norm in EXPLICIT_BUG_LABELS or _BUG_LABEL_SEGMENT_RE.search(norm))
        and norm not in INVALIDATING_LABELS
    ]
    exclusion_matches = [
        raw for raw, norm in normalized_pairs if norm in NON_BUG_EXCLUSION_LABELS
    ]

    has_bug_label = len(explicit_bug_matches) > 0
    matched_signals: list[str] = []

    if invalidating:
        matched_signals.extend(f"invalidating_label:{lbl}" for lbl in invalidating)
        if explicit_bug_matches:
            matched_signals.extend(f"label:{lbl}" for lbl in explicit_bug_matches)
        return BugCandidateAssessment(
            is_bug_labeled=has_bug_label,
            is_bug_candidate=False,
            bug_candidate_status="excluded_invalidated",
            bug_candidate_reason=f"excluded_invalidating_label:{invalidating[0]}",
            matched_signals=matched_signals,
            original_labels=original_labels,
        )

    if explicit_bug_matches:
        matched_signals.extend(f"label:{lbl}" for lbl in explicit_bug_matches)
        return BugCandidateAssessment(
            is_bug_labeled=True,
            is_bug_candidate=True,
            bug_candidate_status="provisional_bug_candidate",
            bug_candidate_reason=f"explicit_bug_label:{explicit_bug_matches[0]}",
            matched_signals=matched_signals,
            original_labels=original_labels,
        )

    if exclusion_matches:
        matched_signals.extend(f"exclusion_label:{lbl}" for lbl in exclusion_matches)
        return BugCandidateAssessment(
            is_bug_labeled=False,
            is_bug_candidate=False,
            bug_candidate_status="excluded_non_bug",
            bug_candidate_reason=f"excluded_label:{exclusion_matches[0]}",
            matched_signals=matched_signals,
            original_labels=original_labels,
        )

    title_match = _TITLE_BUG_SIGNAL_RE.search(title or "")
    if title_match:
        signal = title_match.group(0).strip()
        matched_signals.append(f"title_signal:{signal}")
        return BugCandidateAssessment(
            is_bug_labeled=False,
            is_bug_candidate=True,
            bug_candidate_status="provisional_bug_candidate",
            bug_candidate_reason=f"title_keyword_signal:{signal.lower()}",
            matched_signals=matched_signals,
            original_labels=original_labels,
        )

    # Note: closed state or generic body text is deliberately NOT treated as a bug signal.
    reason = (
        "no_bug_signal_closed_not_assumed_bug"
        if str(state).lower() == "closed"
        else "no_bug_signal"
    )
    return BugCandidateAssessment(
        is_bug_labeled=False,
        is_bug_candidate=False,
        bug_candidate_status="not_bug_candidate",
        bug_candidate_reason=reason,
        matched_signals=matched_signals,
        original_labels=original_labels,
    )
