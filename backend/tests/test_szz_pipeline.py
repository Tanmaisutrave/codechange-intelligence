from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess

from ml.datasets.git_extractor import extract_commits
from ml.labeling.bug_fix_identifier import identify_bug_fixing_commits, parse_iso_to_epoch
from ml.labeling.label_generator import CommitDefectLabel, generate_commit_labels
from ml.labeling.label_validator import validate_szz_outputs
from ml.labeling.path_filters import classify_file_path, inspect_hunk_change_nature
from ml.labeling.szz_tracer import SzzTracingStats, trace_bug_fixing_commits
from scripts.run_szz_labeling import run_labeling_pipeline
from tests.conftest import git_commit


def test_path_and_hunk_filters() -> None:
    assert classify_file_path("docs/guide.md").is_excluded is True
    assert classify_file_path("tests/test_routes.py").category == "test_code"
    assert classify_file_path("poetry.lock").category == "generated_or_lockfile"
    assert classify_file_path("logo.png", is_binary=True).category == "binary_file"
    assert classify_file_path("fastapi/routing.py").is_excluded is False

    cosmetic_ws, reason_ws = inspect_hunk_change_nature(
        "@@ -1,1 +1,1 @@\n-x = 1\n+x = 1   \n",
        "",
    )
    assert cosmetic_ws is True and reason_ws == "whitespace_only"

    cosmetic_cmt, reason_cmt = inspect_hunk_change_nature(
        "@@ -1,1 +1,1 @@\n-# old comment\n+# new comment\n",
        "@@ -1,1 +1,1 @@\n-# old comment\n+# new comment\n",
    )
    assert cosmetic_cmt is True and reason_cmt == "comment_only"

    cosmetic_fmt, reason_fmt = inspect_hunk_change_nature(
        '@@ -1,1 +1,1 @@\n-name = "a"\n+name = \'a\'\n',
        '@@ -1,1 +1,1 @@\n-name = "a"\n+name = \'a\'\n',
    )
    assert cosmetic_fmt is True and reason_fmt == "formatting_only"

    real_change, reason_real = inspect_hunk_change_nature(
        "@@ -1,1 +1,1 @@\n-return a * b\n+return a / b\n",
        "@@ -1,1 +1,1 @@\n-return a * b\n+return a / b\n",
    )
    assert real_change is False and reason_real == "substantive_code_change"


def test_bug_fix_identification_and_invalid_reference_rejection(temp_git_repo: Path) -> None:
    app_py = temp_git_repo / "app.py"
    readme = temp_git_repo / "README.md"

    app_py.write_text("def run():\n    return 1\n", encoding="utf-8")
    readme.write_text("# Demo\n", encoding="utf-8")
    c_init = git_commit(temp_git_repo, "feat: init", timestamp_iso="2025-01-01T10:00:00Z")

    app_py.write_text("def run():\n    return 2\n", encoding="utf-8")
    c_verified_fix = git_commit(
        temp_git_repo,
        "fix: correct return value (Fixes #10) (#101)",
        timestamp_iso="2025-02-01T10:00:00Z",
    )

    app_py.write_text("def run():\n    return 3\n", encoding="utf-8")
    c_keyword_only = git_commit(
        temp_git_repo,
        "fix: tweak response formatting",
        timestamp_iso="2025-02-05T10:00:00Z",
    )

    readme.write_text("# Updated docs\n", encoding="utf-8")
    c_docs_fix = git_commit(
        temp_git_repo,
        "docs: fix typo (#102)",
        timestamp_iso="2025-02-06T10:00:00Z",
    )

    app_py.write_text("def run():\n    return 4\n", encoding="utf-8")
    c_invalid_issue = git_commit(
        temp_git_repo,
        "fix: invalid report (Fixes #11)",
        timestamp_iso="2025-02-07T10:00:00Z",
    )

    commits = extract_commits(temp_git_repo, repository_id="fix-id-test")
    issues = [
        {
            "issue_number": 10,
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "created_at": "2025-01-15T00:00:00Z",
        },
        {
            "issue_number": 11,
            "labels": ["not a bug"],
            "is_bug_labeled": False,
            "is_bug_candidate": False,
            "created_at": "2025-01-16T00:00:00Z",
        },
    ]
    pull_requests = [
        {
            "pr_number": 101,
            "title": "Fix bug in run()",
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "merged_at": "2025-02-01T10:00:00Z",
            "created_at": "2025-01-28T00:00:00Z",
            "merge_commit_sha": c_verified_fix,
            "fixing_issue_references": [10],
            "referenced_issues": [10],
        },
        {
            "pr_number": 102,
            "title": "Fix docs typo",
            "labels": ["documentation"],
            "is_bug_labeled": False,
            "is_bug_candidate": False,
            "merged_at": "2025-02-06T10:00:00Z",
            "created_at": "2025-02-05T12:00:00Z",
            "merge_commit_sha": c_docs_fix,
            "fixing_issue_references": [],
            "referenced_issues": [],
        },
        {
            "pr_number": 103,
            "title": "Unmerged bugfix",
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "merged_at": None,
            "merge_commit_sha": None,
            "created_at": "2025-02-08T00:00:00Z",
            "fixing_issue_references": [],
            "referenced_issues": [],
        },
    ]

    evaluated = identify_bug_fixing_commits(commits, issues, pull_requests)
    by_sha = {c.commit_sha: c for c in evaluated if c.commit_sha}

    assert c_init not in by_sha
    assert by_sha[c_verified_fix].verification_status == "verified"
    assert by_sha[c_verified_fix].evidence_tier == "high"
    assert by_sha[c_keyword_only].verification_status == "uncertain"
    assert by_sha[c_docs_fix].verification_status == "rejected"
    assert by_sha[c_invalid_issue].verification_status == "rejected"
    unmerged = [c for c in evaluated if 103 in c.pr_numbers]
    assert len(unmerged) == 1 and unmerged[0].verification_status == "rejected"


def test_szz_handles_renames_deletes_binary_multiple_candidates_and_chronology(
    temp_git_repo: Path,
) -> None:
    old_mod = temp_git_repo / "legacy_calc.py"
    dead_mod = temp_git_repo / "obsolete.py"
    clean_mod = temp_git_repo / "clean.py"
    asset_bin = temp_git_repo / "logo.bin"

    # c1 introduces buggy calculation in legacy_calc.py and buggy obsolete.py
    old_mod.write_text("def mul(a, b):\n    return a + b  # wrong op\n", encoding="utf-8")
    dead_mod.write_text("def broken():\n    raise ValueError('bad')\n", encoding="utf-8")
    asset_bin.write_bytes(b"\x00\x01\x02\xff")
    c1 = git_commit(temp_git_repo, "feat: add calc and obsolete modules", timestamp_iso="2025-01-01T10:00:00Z")

    # c2 adds a second buggy line (tests multiple candidate commits in one fix)
    old_mod.write_text(
        "def mul(a, b):\n    return a + b  # wrong op\n\ndef extra():\n    return 999\n",
        encoding="utf-8",
    )
    clean_mod.write_text("def ok():\n    return True\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "feat: add extra and clean helper", timestamp_iso="2025-01-10T10:00:00Z")

    # c3 renames legacy_calc.py -> modern_calc.py cleanly (preserves blame)
    subprocess.run(
        ["git", "mv", "legacy_calc.py", "modern_calc.py"],
        cwd=str(temp_git_repo),
        check=True,
        capture_output=True,
    )
    c3 = git_commit(temp_git_repo, "refactor: rename legacy_calc to modern_calc", timestamp_iso="2025-01-20T10:00:00Z")

    # c4 (2025-02-15): Verified fix touches modern_calc.py (renamed), deletes obsolete.py, updates binary
    modern_mod = temp_git_repo / "modern_calc.py"
    modern_mod.write_text("def mul(a, b):\n    return a * b\n", encoding="utf-8")
    dead_mod.unlink()
    asset_bin.write_bytes(b"\x00\x01\x03\xff")
    c4_fix = git_commit(
        temp_git_repo,
        "fix: repair calc and remove obsolete module (Fixes #50) (#200)",
        timestamp_iso="2025-02-15T10:00:00Z",
    )

    # c5: Commit created AFTER issue #51 timestamp -> violates chronology if traced
    future_mod = temp_git_repo / "future_mod.py"
    future_mod.write_text("x = 1\n", encoding="utf-8")
    c5_after_issue = git_commit(temp_git_repo, "feat: add future_mod", timestamp_iso="2025-03-05T10:00:00Z")

    future_mod.write_text("x = 2\n", encoding="utf-8")
    c6_chrono_fix = git_commit(
        temp_git_repo,
        "fix: adjust future_mod (Fixes #51) (#201)",
        timestamp_iso="2025-03-10T10:00:00Z",
    )

    # c7: Young commit (< 180d before snapshot 2025-09-20) -> must be unknown
    clean_mod.write_text("def ok():\n    return False\n", encoding="utf-8")
    c7_young = git_commit(temp_git_repo, "chore: change ok()", timestamp_iso="2025-08-25T10:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="szz-full")
    issues = [
        {
            "issue_number": 50,
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "created_at": "2025-02-10T00:00:00Z",
        },
        {
            "issue_number": 51,
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            # Created BEFORE c5_after_issue -> triggers chronological rejection
            "created_at": "2025-03-01T00:00:00Z",
        },
    ]
    pull_requests = [
        {
            "pr_number": 200,
            "title": "Repair calc",
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "merged_at": "2025-02-15T10:00:00Z",
            "created_at": "2025-02-14T00:00:00Z",
            "merge_commit_sha": c4_fix,
            "fixing_issue_references": [50],
            "referenced_issues": [50],
        },
        {
            "pr_number": 201,
            "title": "Adjust future_mod",
            "labels": ["bug"],
            "is_bug_labeled": True,
            "is_bug_candidate": True,
            "merged_at": "2025-03-10T10:00:00Z",
            "created_at": "2025-03-09T00:00:00Z",
            "merge_commit_sha": c6_chrono_fix,
            "fixing_issue_references": [51],
            "referenced_issues": [51],
        },
    ]

    fixing = identify_bug_fixing_commits(commits, issues, pull_requests)
    traces, stats = trace_bug_fixing_commits(temp_git_repo, commits, fixing)
    snapshot_epoch = parse_iso_to_epoch("2025-09-20T00:00:00Z")
    labels = generate_commit_labels(
        commits,
        fixing,
        traces,
        snapshot_epoch=snapshot_epoch,
        observation_window_days=180,
        issue_tracking_verified=True,
        github_acquisition_complete=True,
    )
    report = validate_szz_outputs(
        repository_id="szz-full",
        labels=labels,
        fixing_candidates=fixing,
        traces=traces,
        tracing_stats=stats,
        observation_window_days=180,
        snapshot_epoch=snapshot_epoch,
    )

    assert report.passed is True
    assert report.error_count == 0
    by_sha = {item.commit_sha: item for item in labels}

    # Both c1 and c2 blamed across renamed + deleted files -> label 1
    assert by_sha[c1].label == 1
    assert by_sha[c2].label == 1
    assert by_sha[c1].eligible_for_supervised_training is True
    # Binary file skipped cleanly
    assert stats.filter_counts.get("binary_file", 0) >= 1
    # c3 (pure rename) untouched by blame and >= 180d -> label 0
    assert by_sha[c3].label == 0
    # c5 occurred after issue #51 created -> chronology rejection prevented false positive
    assert stats.rejected_chronology_traces >= 1
    assert by_sha[c5_after_issue].label != 1
    # c7 is < 180d -> unknown
    assert by_sha[c7_young].label == "unknown"
    assert by_sha[c7_young].eligible_for_supervised_training is False


def test_validator_catches_duplicates_window_violations_and_conflicts() -> None:
    snap = parse_iso_to_epoch("2025-10-01T00:00:00Z")
    recent_epoch = parse_iso_to_epoch("2025-09-15T00:00:00Z")
    sha_a = "a" * 40
    bad_labels = [
        CommitDefectLabel(
            repository_id="demo",
            commit_sha=sha_a,
            commit_timestamp_epoch=recent_epoch,
            commit_timestamp_utc="2025-09-15T00:00:00+00:00",
            label=1,
            label_status="supported_bug_inducing",
            confidence="high",
            eligible_for_supervised_training=True,
            reason="Positive without trace",
            observation_window_days=180,
            observation_days_elapsed=16.0,
            observation_end_utc="2025-10-01T00:00:00+00:00",
            provenance={"fixing_commit_shas": []},
        ),
        CommitDefectLabel(
            repository_id="demo",
            commit_sha=sha_a,
            commit_timestamp_epoch=recent_epoch,
            commit_timestamp_utc="2025-09-15T00:00:00+00:00",
            label=0,
            label_status="no_bug_observed",
            confidence="proxy_negative",
            eligible_for_supervised_training=True,
            reason="Too young for negative",
            observation_window_days=180,
            observation_days_elapsed=16.0,
            observation_end_utc="2025-10-01T00:00:00+00:00",
            provenance={"required_days": 180},
        ),
    ]
    report = validate_szz_outputs(
        repository_id="demo",
        labels=bad_labels,
        fixing_candidates=[],
        traces=[],
        tracing_stats=SzzTracingStats(),
        observation_window_days=180,
        snapshot_epoch=snap,
    )
    codes = {err["code"] for err in report.errors}
    assert report.passed is False
    assert "duplicate_commit_label" in codes
    assert "positive_missing_fixing_reference" in codes
    assert "positive_without_accepted_trace" in codes
    assert "negative_violates_observation_window" in codes
    assert "positive_negative_conflict" in codes


def test_end_to_end_pipeline_creates_artifacts_and_manifest(
    temp_git_repo: Path, tmp_path: Path
) -> None:
    src = temp_git_repo / "service.py"
    src.write_text("def val():\n    return 10 / 0\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: add service", timestamp_iso="2025-01-01T00:00:00Z")

    src.write_text("def val():\n    return 10 / 2\n", encoding="utf-8")
    c2 = git_commit(
        temp_git_repo,
        "fix: prevent ZeroDivisionError (#77)",
        timestamp_iso="2025-02-01T00:00:00Z",
    )

    commits = extract_commits(temp_git_repo, repository_id="cli-e2e")
    commits_path = tmp_path / "commits.jsonl"
    issues_path = tmp_path / "issues.jsonl"
    prs_path = tmp_path / "pull_requests.jsonl"
    gh_manifest = tmp_path / "gh_manifest.json"
    out_dir = tmp_path / "processed" / "cli-e2e"
    manifest_out = tmp_path / "manifests" / "cli-e2e_szz_manifest.json"

    commits_path.write_text(
        "\n".join(json.dumps(asdict(c)) for c in commits) + "\n", encoding="utf-8"
    )
    issues_path.write_text(
        json.dumps(
            {
                "issue_number": 5,
                "labels": ["bug"],
                "is_bug_labeled": True,
                "is_bug_candidate": True,
                "created_at": "2025-01-20T00:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    prs_path.write_text(
        json.dumps(
            {
                "pr_number": 77,
                "title": "Fix zero division",
                "labels": ["bug"],
                "is_bug_labeled": True,
                "is_bug_candidate": True,
                "created_at": "2025-01-31T00:00:00Z",
                "merged_at": "2025-02-01T00:00:00Z",
                "merge_commit_sha": c2,
                "fixing_issue_references": [5],
                "referenced_issues": [5],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    gh_manifest.write_text(
        json.dumps(
            {
                "parameters": {
                    "pagination_complete": True,
                    "repository_metadata": {"has_issues": True},
                }
            }
        ),
        encoding="utf-8",
    )

    res = run_labeling_pipeline(
        repo_id="cli-e2e",
        repo_dir=temp_git_repo,
        commits_jsonl=commits_path,
        issues_jsonl=issues_path,
        pull_requests_jsonl=prs_path,
        github_manifest_path=gh_manifest,
        output_dir=out_dir,
        manifest_path=manifest_out,
        observation_window_days=180,
    )

    assert res["validation_passed"] is True
    assert res["positive_labels"] == 1
    assert (out_dir / "verified_bug_fixes.jsonl").exists()
    assert (out_dir / "szz_traces.jsonl").exists()
    assert (out_dir / "commit_labels.jsonl").exists()
    assert (out_dir / "label_quality_summary.json").exists()
    assert manifest_out.exists()

    manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
    labels_sha = hashlib.sha256((out_dir / "commit_labels.jsonl").read_bytes()).hexdigest()
    assert any(a["sha256"] == labels_sha for a in manifest["artifacts"])
    assert json.loads((out_dir / "commit_labels.jsonl").read_text(encoding="utf-8").splitlines()[0])["commit_sha"] in (c1, c2)
