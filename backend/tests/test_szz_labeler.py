from pathlib import Path
from ml.datasets.git_extractor import extract_commits
from ml.labeling.szz_labeler import (
    BugIssueReference,
    is_non_production_path,
    parse_iso_to_epoch,
    run_refined_szz_labeling,
)
from tests.conftest import git_commit


def test_non_production_path_filtering() -> None:
    assert is_non_production_path("README.md") is True
    assert is_non_production_path("docs/architecture.rst") is True
    assert is_non_production_path("tests/test_payment.py") is True
    assert is_non_production_path("src/auth/token.test.ts") is True
    assert is_non_production_path("src/payments/service.py") is False


def test_szz_chronology_observation_window_and_filters(temp_git_repo: Path) -> None:
    src = temp_git_repo / "calc.py"
    docs = temp_git_repo / "README.md"

    # c1: Buggy line introduced early (2025-01-01)
    src.write_text("def divide(a, b):\n    return a * b  # bug\n", encoding="utf-8")
    docs.write_text("# Docs\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: add divide function", timestamp_iso="2025-01-01T10:00:00Z")

    # c2: Whitespace-only edit + docs edit (2025-02-01) -> should NOT be blamed
    src.write_text("def divide(a, b):\n    return a * b  # bug   \n", encoding="utf-8")
    docs.write_text("# Docs updated\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "docs: tidy readme and trailing spaces", timestamp_iso="2025-02-01T10:00:00Z")

    # c3: Clean old commit untouched by fix (2025-02-15) -> >= 180d old -> label 0
    helper = temp_git_repo / "helper.py"
    helper.write_text("def noop():\n    return None\n", encoding="utf-8")
    c3 = git_commit(temp_git_repo, "feat: add helper", timestamp_iso="2025-02-15T10:00:00Z")

    # c4: Bug-fix commit linked to issue #42 (2025-03-10), issue created 2025-03-05
    src.write_text("def divide(a, b):\n    return a / b\n", encoding="utf-8")
    c4 = git_commit(temp_git_repo, "fix: correct division operator (Fixes #42)", timestamp_iso="2025-03-10T10:00:00Z")

    # c5: Recent commit (< 180d before snapshot 2025-09-15) -> must be 'unknown'
    helper.write_text("def noop():\n    return True\n", encoding="utf-8")
    c5 = git_commit(temp_git_repo, "chore: update helper return", timestamp_iso="2025-08-20T10:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="szz-test")
    bug_issues = {
        42: BugIssueReference(
            issue_number=42,
            created_at_epoch=parse_iso_to_epoch("2025-03-05T09:00:00Z"),
            is_bug_labeled=True,
        )
    }
    snapshot_epoch = parse_iso_to_epoch("2025-09-15T00:00:00Z")

    labels, summary = run_refined_szz_labeling(
        temp_git_repo,
        commits,
        bug_issues,
        snapshot_epoch=snapshot_epoch,
        observation_window_days=180,
        issue_tracking_verified=True,
    )
    by_sha = {item.commit_sha: item for item in labels}

    assert by_sha[c1].label == 1
    assert by_sha[c1].confidence == "high"
    assert by_sha[c1].provenance["issue_numbers"] == [42]

    # c2 was whitespace/docs only, >= 180 days old, not blamed
    assert by_sha[c2].label == 0
    # c3 is clean & >= 180 days old
    assert by_sha[c3].label == 0
    # c5 is < 180 days old -> must be unknown (never 0!)
    assert by_sha[c5].label == "unknown"
    assert "observation window" in by_sha[c5].reason.lower()
    assert summary.positive_count == 1
    assert summary.unknown_count >= 1


def test_szz_chronology_rejects_future_candidate_and_unverified_repo(temp_git_repo: Path) -> None:
    src = temp_git_repo / "mod.py"
    src.write_text("val = 1\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: add mod", timestamp_iso="2025-04-01T10:00:00Z")

    src.write_text("val = 2\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "fix: update mod (Fixes #99)", timestamp_iso="2025-04-10T10:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="chrono-test")
    # Issue #99 created BEFORE c1 -> chronological constraint c1 < issue_created fails!
    bug_issues = {
        99: BugIssueReference(
            issue_number=99,
            created_at_epoch=parse_iso_to_epoch("2025-03-01T00:00:00Z"),
            is_bug_labeled=True,
        )
    }
    snapshot_epoch = parse_iso_to_epoch("2026-01-01T00:00:00Z")

    labels, summary = run_refined_szz_labeling(
        temp_git_repo,
        commits,
        bug_issues,
        snapshot_epoch=snapshot_epoch,
        observation_window_days=180,
        issue_tracking_verified=False,
    )
    by_sha = {item.commit_sha: item for item in labels}

    assert summary.rejected_chronology_candidates >= 1
    assert by_sha[c1].label == "unknown"
    assert by_sha[c2].label == "unknown"
