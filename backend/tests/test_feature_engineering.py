from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

import pytest

from ml.datasets.git_extractor import (
    ChangedFileRecord,
    ExtractedCommitRecord,
    extract_commits,
)
from ml.features.ast_features import compute_python_ast_metrics
from ml.features.commit_features import extract_commit_features
from ml.features.entropy_features import normalized_shannon_entropy
from ml.features.feature_builder import (
    FEATURE_SCHEMA_DEFINITIONS,
    build_commit_feature_dataset,
)
from ml.features.feature_validator import validate_feature_dataset
from ml.labeling.szz_labeler import parse_iso_to_epoch
from scripts.build_features import run_feature_pipeline
from tests.conftest import git_commit


def _git_commit_as_author(
    repo_dir: Path,
    message: str,
    *,
    timestamp_iso: str,
    author_name: str,
    author_email: str,
) -> str:
    env = os.environ.copy()
    env["GIT_AUTHOR_DATE"] = timestamp_iso
    env["GIT_COMMITTER_DATE"] = timestamp_iso
    env["GIT_AUTHOR_NAME"] = author_name
    env["GIT_AUTHOR_EMAIL"] = author_email
    subprocess.run(["git", "add", "-A"], cwd=str(repo_dir), env=env, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", message], cwd=str(repo_dir), env=env, check=True, capture_output=True)
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(repo_dir), check=True, capture_output=True, text=True
    ).stdout.strip()


def test_commit_and_entropy_edge_cases() -> None:
    c = ExtractedCommitRecord(
        repository_id="demo",
        commit_sha="a" * 40,
        parent_shas=["b" * 40, "c" * 40],
        author_name="Alice",
        author_email="alice@example.com",
        author_timestamp_epoch=1700000000,
        author_timestamp_iso="2023-11-14T22:13:20+00:00",
        committer_name="GitHub",
        committer_email="noreply@github.com",
        committer_timestamp_epoch=1700000000,
        committer_timestamp_iso="2023-11-14T22:13:20+00:00",
        message="fix: resolve edge case regression",
        changed_files=[
            ChangedFileRecord("src/a.py", None, "modified", 10, 5, False),
            ChangedFileRecord("tests/test_a.py", None, "added", 15, 0, False),
            ChangedFileRecord("old.txt", "older.txt", "renamed", 0, 0, False),
            ChangedFileRecord("dead.bin", None, "deleted", 0, 0, True),
        ],
    )
    feats = extract_commit_features(c)
    assert feats["files_changed"] == 4
    assert feats["lines_added"] == 25
    assert feats["lines_deleted"] == 5
    assert feats["total_churn"] == 30
    assert feats["avg_churn_per_file"] == 7.5
    assert feats["max_file_churn"] == 15
    assert feats["files_added"] == 1
    assert feats["files_modified"] == 1
    assert feats["files_deleted"] == 1
    assert feats["files_renamed"] == 1
    assert feats["directories_affected"] == 3
    assert feats["extensions_affected"] == 3
    assert feats["msg_has_fix_token"] == 1
    assert feats["msg_has_test_token"] == 0
    assert feats["is_merge_commit"] == 1
    assert feats["num_parents"] == 2

    # Entropy mathematical properties
    assert normalized_shannon_entropy([]) == 0.0
    assert normalized_shannon_entropy([10]) == 0.0
    assert normalized_shannon_entropy([0, 0, 0]) == 0.0
    assert normalized_shannon_entropy([5, 5]) == pytest.approx(1.0)
    assert 0.0 < normalized_shannon_entropy([90, 10]) < 1.0


def test_python_ast_and_unsupported_files() -> None:
    src = (
        "import os\n"
        "from pathlib import Path\n\n"
        "class Worker:\n"
        "    def run(self, items):\n"
        "        for x in items:\n"
        "            if x > 0:\n"
        "                try:\n"
        "                    return x\n"
        "                except ValueError:\n"
        "                    raise\n"
        "        return 0\n"
    )
    metrics = compute_python_ast_metrics(src)
    assert metrics is not None
    assert metrics.function_count == 1
    assert metrics.class_count == 1
    assert metrics.conditional_count == 1
    assert metrics.loop_count == 1
    assert metrics.exception_handling_count == 3  # Try + ExceptHandler + Raise
    assert metrics.import_count == 2
    assert metrics.max_nesting_depth >= 5
    assert metrics.function_lengths == [8]
    assert compute_python_ast_metrics("def broken(: pass") is None


def test_same_timestamp_isolation_renames_ast_and_future_leakage(
    temp_git_repo: Path,
) -> None:
    app_py = temp_git_repo / "app.py"
    docs_md = temp_git_repo / "README.md"
    bin_f = temp_git_repo / "icon.bin"

    # c1 (2025-01-04 Saturday 14:00 UTC): new files -> parent AST unavailable (None), weekend=1
    app_py.write_text("def f(x):\n    return x\n", encoding="utf-8")
    docs_md.write_text("# Docs\n", encoding="utf-8")
    bin_f.write_bytes(b"\x00\x01\x02")
    c1 = _git_commit_as_author(
        temp_git_repo,
        "feat: initial commit",
        timestamp_iso="2025-01-04T14:00:00Z",
        author_name="Alice Display A",
        author_email="alice@dev.io",
    )

    # c2 & c3 SHARE EXACT SAME TIMESTAMP 2025-01-10T10:00:00Z (same author email, different display name)
    # Also c2 changes app.py to add a nested loop; c2's pre-commit AST must see ONLY c1's version (depth=1)!
    app_py.write_text(
        "def f(x):\n    if x > 0:\n        for i in range(x):\n            pass\n    return x\n",
        encoding="utf-8",
    )
    c2 = _git_commit_as_author(
        temp_git_repo,
        "refactor: update f",
        timestamp_iso="2025-01-10T10:00:00Z",
        author_name="Alice B.",
        author_email="ALICE@dev.io",
    )

    ts_file = temp_git_repo / "helper.ts"
    ts_file.write_text("export const x = 1;\n", encoding="utf-8")
    c3 = _git_commit_as_author(
        temp_git_repo,
        "feat: add ts helper",
        timestamp_iso="2025-01-10T10:00:00Z",
        author_name="Alice B.",
        author_email="alice@dev.io",
    )

    # c4 (2025-02-01): Rename app.py -> core_app.py (continuity preserved; pre-commit AST reads c2/c3's tree)
    subprocess.run(["git", "mv", "app.py", "core_app.py"], cwd=str(temp_git_repo), check=True, capture_output=True)
    c4_rename = _git_commit_as_author(
        temp_git_repo,
        "refactor: rename app to core_app",
        timestamp_iso="2025-02-01T10:00:00Z",
        author_name="Bob",
        author_email="bob@dev.io",
    )

    # Baseline commits up to c4 WITHOUT future fix c5
    commits_prefix = extract_commits(temp_git_repo, repository_id="leak-test")
    labels_prefix = {
        c.commit_sha: {
            "repository_id": "leak-test",
            "commit_sha": c.commit_sha,
            "label": 0,
            "confidence": "proxy_negative",
            "label_status": "no_bug_observed",
            "reason": "clean",
            "observation_end_utc": "2026-01-01T00:00:00+00:00",
        }
        for c in commits_prefix
    }

    recs_before, schema = build_commit_feature_dataset(
        commits=commits_prefix,
        labels_by_sha=labels_prefix,
        repo_dir=temp_git_repo,
        traces=[],
        verified_fix_shas=set(),
    )
    before_by_sha = {r["commit_sha"]: r["features"] for r in recs_before}

    # Now add c5 (2025-03-01): Future bug-fixing commit confirming c1 was bug-inducing!
    core_py = temp_git_repo / "core_app.py"
    core_py.write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
    c5_fix = _git_commit_as_author(
        temp_git_repo,
        "fix: correct bug in f (#1)",
        timestamp_iso="2025-03-01T10:00:00Z",
        author_name="Bob",
        author_email="bob@dev.io",
    )
    # And c6 (2025-04-01) by Alice AFTER c5_fix confirmed c1's defect (should now see author_prev_bug_inducing_count=1!)
    docs_md.write_text("# Updated Docs\n", encoding="utf-8")
    c6_after_fix = _git_commit_as_author(
        temp_git_repo,
        "docs: update readme",
        timestamp_iso="2025-04-01T10:00:00Z",
        author_name="Alice",
        author_email="alice@dev.io",
    )

    commits_full = extract_commits(temp_git_repo, repository_id="leak-test")
    c5_epoch = parse_iso_to_epoch("2025-03-01T10:00:00Z")
    labels_full = {
        c1: {"repository_id": "leak-test", "commit_sha": c1, "label": 1, "confidence": "high", "label_status": "supported_bug_inducing", "reason": "traced", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
        c2: {"repository_id": "leak-test", "commit_sha": c2, "label": 0, "confidence": "proxy_negative", "label_status": "no_bug_observed", "reason": "clean", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
        c3: {"repository_id": "leak-test", "commit_sha": c3, "label": 0, "confidence": "proxy_negative", "label_status": "no_bug_observed", "reason": "clean", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
        c4_rename: {"repository_id": "leak-test", "commit_sha": c4_rename, "label": 0, "confidence": "proxy_negative", "label_status": "no_bug_observed", "reason": "clean", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
        c5_fix: {"repository_id": "leak-test", "commit_sha": c5_fix, "label": "unknown", "confidence": "none", "label_status": "incomplete_observation_window", "reason": "young", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
        c6_after_fix: {"repository_id": "leak-test", "commit_sha": c6_after_fix, "label": "unknown", "confidence": "none", "label_status": "incomplete_observation_window", "reason": "young", "observation_end_utc": "2026-01-01T00:00:00+00:00"},
    }
    traces_full = [
        {
            "szz_status": "accepted",
            "candidate_commit_sha": c1,
            "fixing_commit_sha": c5_fix,
            "fixing_commit_timestamp_epoch": c5_epoch,
            "file_path": "app.py",
        }
    ]
    recs_full, _ = build_commit_feature_dataset(
        commits=commits_full,
        labels_by_sha=labels_full,
        repo_dir=temp_git_repo,
        traces=traces_full,
        verified_fix_shas={c5_fix},
    )
    full_by_sha = {r["commit_sha"]: r for r in recs_full}

    # PROOF OF ZERO FUTURE LEAKAGE: every feature for c1..c4 is identical even after future fix & label 1 added!
    for sha in (c1, c2, c3, c4_rename):
        assert full_by_sha[sha]["features"] == before_by_sha[sha]

    # c1 checks: root commit on Saturday -> AST unavailable (all None), repo_hist=0, author_prev=0
    f1 = full_by_sha[c1]["features"]
    assert f1["is_weekend"] == 1
    assert f1["commit_hour_utc"] == 14
    assert f1["ast_py_files_analyzed"] == 0
    assert f1["ast_function_count_sum"] is None
    assert f1["repo_hist_commit_count"] == 0
    assert f1["days_since_prev_repo_commit"] is None
    assert f1["author_days_since_prev_commit"] is None

    # c2 & c3 SAME-TIMESTAMP ISOLATION:
    # Both share timestamp 2025-01-10T10:00:00Z by alice@dev.io -> neither sees the other!
    f2 = full_by_sha[c2]["features"]
    f3 = full_by_sha[c3]["features"]
    assert f2["author_prev_commit_count"] == 1  # resolved via alice@dev.io despite display name change!
    assert f3["author_prev_commit_count"] == 1  # must NOT see c2 at same timestamp!
    assert f2["repo_hist_commit_count"] == 1
    assert f3["repo_hist_commit_count"] == 1
    # c2's pre-commit AST sees c1's simple function (nesting depth 1, NOT c2's new nested loop depth 3!)
    assert f2["ast_py_files_analyzed"] == 1
    assert f2["ast_conditional_count_sum"] == 0
    # c3 touches only .ts -> unsupported language -> ast metrics MUST be None
    assert f3["ast_py_files_analyzed"] == 0
    assert f3["ast_function_count_sum"] is None

    # c4 rename continuity: Bob renames app.py -> core_app.py
    # Must inherit app.py's 2 prior changes (c1, c2) and c2's nested loop AST (conditional=1, loop=1)!
    # Bug c1 was NOT fixed yet at c4 (2025-02-01 < 2025-03-01), so file_prev_bug_inducing_sum == 0!
    f4 = full_by_sha[c4_rename]["features"]
    assert f4["file_prev_changes_sum"] == 2
    assert f4["file_prev_bug_inducing_sum"] == 0
    assert f4["ast_conditional_count_sum"] == 1
    assert f4["ast_loop_count_sum"] == 1

    # c5 (2025-03-01) is the fixing commit itself: fix commit occurs AT c5_epoch, not strictly < c5_epoch
    assert full_by_sha[c5_fix]["features"]["file_prior_bug_fix_sum"] == 0

    # c6 (2025-04-01) happens AFTER c5 confirmed c1's defect -> now historical bug count == 1!
    assert full_by_sha[c6_after_fix]["features"]["author_prev_bug_inducing_count"] == 1
    # Unknown label preserved cleanly
    assert full_by_sha[c6_after_fix]["label"] == "unknown"
    assert full_by_sha[c6_after_fix]["is_proxy_negative"] is False
    assert full_by_sha[c6_after_fix]["eligible_for_supervised_training"] is False

    # Run validator across full dataset -> zero errors, leakage passed!
    summary = validate_feature_dataset(
        repository_id="leak-test",
        records=recs_full,
        schema_defs=schema,
        expected_commit_count=len(commits_full),
        commits=commits_full,
        earliest_fix_confirm_epoch=c5_epoch,
    )
    assert summary.passed is True
    assert summary.leakage_checks_passed is True
    assert summary.error_count == 0
    assert summary.positive_count == 1
    assert summary.proxy_negative_count == 3
    assert summary.unknown_count == 2


def test_feature_validator_catches_leakage_nan_negative_and_fabricated_ast() -> None:
    sha1 = "a" * 40
    sha2 = "b" * 40
    bad_records = [
        {
            "repository_id": "bad",
            "commit_sha": sha1,
            "commit_timestamp_epoch": 1700000100,
            "commit_timestamp_utc": "2023-11-14T22:15:00+00:00",
            "label": "unknown",
            "label_confidence": "none",
            "label_status": "young",
            "label_reason": "too recent",
            "is_proxy_negative": True,  # mismatch!
            "eligible_for_supervised_training": True,  # invalid for unknown!
            "observation_end_date": "2024-01-01T00:00:00+00:00",
            "features": {
                d["name"]: (
                    0
                    if not d.get("nullable")
                    else None
                )
                for d in FEATURE_SCHEMA_DEFINITIONS
            },
        },
        {
            "repository_id": "bad",
            "commit_sha": sha2,
            "commit_timestamp_epoch": 1700000050,  # out-of-order!
            "commit_timestamp_utc": "2023-11-14T22:14:10+00:00",
            "label": 0,
            "label_confidence": "proxy_negative",
            "label_status": "no_bug_observed",
            "label_reason": "clean",
            "is_proxy_negative": True,
            "eligible_for_supervised_training": True,
            "observation_end_date": "2024-01-01T00:00:00+00:00",
            "features": {
                d["name"]: (
                    0
                    if not d.get("nullable")
                    else None
                )
                for d in FEATURE_SCHEMA_DEFINITIONS
            },
        },
    ]
    bad_records[0]["features"]["files_changed"] = -1
    bad_records[0]["features"]["avg_churn_per_file"] = float("nan")
    bad_records[0]["features"]["ast_py_files_analyzed"] = 0
    bad_records[0]["features"]["ast_function_count_sum"] = 5  # fabricated AST!
    bad_records[1]["features"]["author_prev_commit_count"] = 3  # earliest commit leak!

    summary = validate_feature_dataset(
        repository_id="bad",
        records=bad_records,
        schema_defs=FEATURE_SCHEMA_DEFINITIONS,
        expected_commit_count=2,
    )
    codes = {e["code"] for e in summary.errors}
    assert summary.passed is False
    assert summary.leakage_checks_passed is False
    assert "proxy_negative_flag_mismatch" in codes
    assert "unknown_marked_training_eligible" in codes
    assert "incorrect_commit_ordering" in codes
    assert "negative_count_or_metric" in codes
    assert "nan_or_inf_feature" in codes
    assert "fabricated_ast_metric_for_unsupported_files" in codes
    assert "earliest_commit_has_future_history_leak" in codes


def test_build_features_cli_pipeline_reproducible_and_verified(
    temp_git_repo: Path, tmp_path: Path
) -> None:
    mod = temp_git_repo / "mod.py"
    mod.write_text("def x():\n    return 1\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: init", timestamp_iso="2025-01-01T00:00:00Z")
    mod.write_text("def x():\n    return 2\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "fix: adjust", timestamp_iso="2025-02-01T00:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="feat-e2e")
    commits_path = tmp_path / "commits.jsonl"
    labels_path = tmp_path / "commit_labels.jsonl"
    out_dir_1 = tmp_path / "out1"
    out_dir_2 = tmp_path / "out2"

    commits_path.write_text(
        "\n".join(json.dumps(asdict(c)) for c in commits) + "\n", encoding="utf-8"
    )
    labels_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "repository_id": "feat-e2e",
                        "commit_sha": c1,
                        "label": 0,
                        "confidence": "proxy_negative",
                        "label_status": "no_bug_observed",
                        "reason": "clean",
                        "observation_end_utc": "2026-01-01T00:00:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "repository_id": "feat-e2e",
                        "commit_sha": c2,
                        "label": "unknown",
                        "confidence": "none",
                        "label_status": "incomplete_observation_window",
                        "reason": "young",
                        "observation_end_utc": "2026-01-01T00:00:00+00:00",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    r1 = run_feature_pipeline(
        repo_id="feat-e2e",
        repo_dir=temp_git_repo,
        commits_jsonl=commits_path,
        labels_jsonl=labels_path,
        traces_jsonl=None,
        fixes_jsonl=None,
        output_dir=out_dir_1,
    )
    r2 = run_feature_pipeline(
        repo_id="feat-e2e",
        repo_dir=temp_git_repo,
        commits_jsonl=commits_path,
        labels_jsonl=labels_path,
        traces_jsonl=None,
        fixes_jsonl=None,
        output_dir=out_dir_2,
    )

    assert r1["validation_passed"] is True
    assert r1["leakage_checks_passed"] is True
    assert (out_dir_1 / "commit_features.jsonl").read_bytes() == (
        out_dir_2 / "commit_features.jsonl"
    ).read_bytes()

    manifest = json.loads((out_dir_1 / "feature_build_manifest.json").read_text(encoding="utf-8"))
    feat_sha = hashlib.sha256((out_dir_1 / "commit_features.jsonl").read_bytes()).hexdigest()
    assert any(a["sha256"] == feat_sha for a in manifest["artifacts"])
    assert (out_dir_1 / "feature_schema.json").exists()
    assert (out_dir_1 / "feature_quality_summary.json").exists()
