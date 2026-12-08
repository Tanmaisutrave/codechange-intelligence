from __future__ import annotations

from pathlib import Path

import pytest

from app.ml.cross_language_features import (
    SCHEMA_SET_A_ID,
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    build_cross_language_feature_dataset,
    get_experimental_schema_columns,
    validate_cross_language_records,
)
from app.ml.diff_hunk_extractor import extract_diff_hunk_stats_for_repo
from ml.datasets.git_extractor import extract_commits
from tests.conftest import git_commit


def test_experimental_schema_versions_and_subset_consistency() -> None:
    cols_a = get_experimental_schema_columns(SCHEMA_SET_A_ID)
    cols_b = get_experimental_schema_columns(SCHEMA_SET_B_ID)
    cols_c = get_experimental_schema_columns(SCHEMA_SET_C_ID)

    assert len(cols_a) == 68
    assert len(cols_b) == 73
    assert len(cols_c) == 93
    assert cols_c[: len(cols_b)] == cols_b
    assert not any(c.startswith("ast_") for c in cols_b)
    assert not any(c.startswith("ast_") for c in cols_c)


def test_diff_hunk_extractor_and_cross_language_null_and_bounds(temp_git_repo: Path) -> None:
    (temp_git_repo / "svc.ts").write_text(
        "export function calc(x: number): number {\n  if (x > 0) { return x * 2; }\n  return 0;\n}\n",
        encoding="utf-8",
    )
    (temp_git_repo / "README.md").write_text("# App\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: init ts and docs", timestamp_iso="2025-01-01T10:00:00Z")

    (temp_git_repo / "svc.ts").write_text(
        "export function calc(x: number): number {\n  if (x > 10) { return x * 3; }\n  return 1;\n}\n",
        encoding="utf-8",
    )
    c2 = git_commit(temp_git_repo, "fix: adjust threshold", timestamp_iso="2025-01-02T10:00:00Z")

    # Broken TS file in commit 3 must still parse commit 2 cleanly, then commit 3 sees broken parent only after commit 3
    (temp_git_repo / "broken.ts").write_text("export function broken( { if = ;", encoding="utf-8")
    c3 = git_commit(temp_git_repo, "chore: add broken file", timestamp_iso="2025-01-03T10:00:00Z")

    # Modify broken.ts -> commit 4 sees parse_error on parent blob and preserves null metrics
    (temp_git_repo / "broken.ts").write_text("export const fixed = 1;\n", encoding="utf-8")
    c4 = git_commit(temp_git_repo, "fix: repair broken ts", timestamp_iso="2025-01-04T10:00:00Z")

    hunks = extract_diff_hunk_stats_for_repo(temp_git_repo)
    assert hunks[c2].diff_hunk_count >= 1
    assert hunks[c2].max_diff_hunk_size >= 1

    commits = extract_commits(temp_git_repo, repository_id="ts-repo")
    labels_by_sha = {
        c.commit_sha: {
            "repository_id": "ts-repo",
            "commit_sha": c.commit_sha,
            "label": 0,
            "label_confidence": "proxy_negative",
            "label_status": "clean",
            "eligible_for_supervised_training": True,
        }
        for c in commits
    }

    records, _defs = build_cross_language_feature_dataset(
        commits=commits,
        labels_by_sha=labels_by_sha,
        repo_dir=temp_git_repo,
    )
    val = validate_cross_language_records(records, schema_id=SCHEMA_SET_C_ID)
    assert val["passed"] is True, val["errors"]

    by_sha = {r["commit_sha"]: r for r in records}
    # C2 modifies pre-existing svc.ts -> valid TypeScript structural AST metrics populated
    f2 = by_sha[c2]["features"]
    assert f2["struct_parsed_files_count"] == 1
    assert f2["struct_parse_errors"] == 0
    assert f2["struct_function_count_sum"] == 1
    assert f2["changed_line_ratio"] is not None

    # C3 only adds a brand new file -> parent has no broken.ts, so struct_parsed_files_count == 0 & structural metrics None
    f3 = by_sha[c3]["features"]
    assert f3["struct_parsed_files_count"] == 0
    assert f3["struct_function_count_sum"] is None

    # C4 modifies pre-existing broken.ts (whose parent[0] has syntax error) -> parse error recorded, metrics None (not 0)
    f4 = by_sha[c4]["features"]
    assert f4["struct_parse_errors"] == 1
    assert f4["struct_parsed_files_count"] == 0
    assert f4["struct_function_count_sum"] is None


def test_cross_language_historical_no_future_leakage_and_same_timestamp_isolation(
    temp_git_repo: Path,
) -> None:
    (temp_git_repo / "mod.js").write_text("function f(x) { return x; }\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: c1", timestamp_iso="2025-01-01T00:00:00Z")

    (temp_git_repo / "mod.js").write_text("function f(x) { return x + 1; }\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "feat: c2", timestamp_iso="2025-01-02T00:00:00Z")

    # Future bug-inducing commit c3 with same timestamp sibling c3_sib, plus future fix c4
    (temp_git_repo / "other.js").write_text("export const y = 2;\n", encoding="utf-8")
    c3 = git_commit(temp_git_repo, "feat: c3", timestamp_iso="2025-01-05T00:00:00Z")

    (temp_git_repo / "other2.js").write_text("export const z = 3;\n", encoding="utf-8")
    c3_sib = git_commit(temp_git_repo, "feat: c3 sibling", timestamp_iso="2025-01-05T00:00:00Z")

    commits_sub = [c for c in extract_commits(temp_git_repo, repository_id="js") if c.commit_sha in {c1, c2}]
    commits_full = extract_commits(temp_git_repo, repository_id="js")

    labels_full = {
        c.commit_sha: {
            "repository_id": "js",
            "commit_sha": c.commit_sha,
            "label": 1 if c.commit_sha == c1 else 0,
            "label_confidence": "high" if c.commit_sha == c1 else "proxy_negative",
            "eligible_for_supervised_training": True,
        }
        for c in commits_full
    }
    labels_sub = {k: v for k, v in labels_full.items() if k in {c1, c2}}

    # Inject future accepted trace confirming c1 as buggy ONLY at 2025-01-10 (after c2 and c3!)
    future_traces = [
        {
            "szz_status": "accepted",
            "candidate_commit_sha": c1,
            "file_path": "mod.js",
            "fixing_commit_timestamp_epoch": 1736467200,  # 2025-01-10
        }
    ]

    rec_sub, _ = build_cross_language_feature_dataset(
        commits=commits_sub, labels_by_sha=labels_sub, repo_dir=temp_git_repo
    )
    rec_full, _ = build_cross_language_feature_dataset(
        commits=commits_full,
        labels_by_sha=labels_full,
        repo_dir=temp_git_repo,
        traces=future_traces,
    )

    sub_map = {r["commit_sha"]: r["features"] for r in rec_sub}
    full_map = {r["commit_sha"]: r["features"] for r in rec_full}

    # Future commits and future SZZ fix traces must NEVER leak into c1 or c2 features
    assert sub_map[c1] == full_map[c1]
    assert sub_map[c2] == full_map[c2]
    assert full_map[c2]["author_prev_bug_inducing_count"] == 0
    assert full_map[c2]["file_prev_bug_inducing_sum"] == 0

    # Same-timestamp commits (c3 and c3_sib) must both see repo_hist_commit_count == 2 (only c1, c2)
    assert full_map[c3]["repo_hist_commit_count"] == 2
    assert full_map[c3_sib]["repo_hist_commit_count"] == 2
