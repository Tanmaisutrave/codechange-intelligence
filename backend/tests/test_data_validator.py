import json
from pathlib import Path
from ml.datasets.data_validator import validate_commits_jsonl
from ml.datasets.git_extractor import extract_commits, get_repository_head_sha, save_commits_jsonl
from ml.datasets.provenance import write_provenance_manifest
from tests.conftest import git_commit


def test_validator_passes_on_valid_repo_and_computes_metrics(
    temp_git_repo: Path, tmp_path: Path
) -> None:
    utf8_file = temp_git_repo / "docs_español.md"
    utf8_file.write_text("# Hola\n", encoding="utf-8")
    bin_file = temp_git_repo / "logo.bin"
    bin_file.write_bytes(b"\x00\x01\x02\xff")
    c1 = git_commit(temp_git_repo, "feat: add utf8 doc and binary asset", timestamp_iso="2025-01-01T10:00:00Z")

    code_file = temp_git_repo / "service.py"
    code_file.write_text("def run():\n    return 1\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "feat: add service", timestamp_iso="2025-02-01T12:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="fixture-repo")
    jsonl_path = save_commits_jsonl(commits, tmp_path / "commits.jsonl")
    manifest_path = tmp_path / "manifest.json"
    write_provenance_manifest(
        manifest_path,
        stage="git_commit_extraction",
        repository="fixture-repo",
        head_sha=get_repository_head_sha(temp_git_repo),
        parameters={"commit_count": len(commits)},
        artifacts=[jsonl_path],
    )

    report = validate_commits_jsonl(
        jsonl_path,
        repo_dir=temp_git_repo,
        manifest_path=manifest_path,
    )

    assert report.passed is True
    assert report.total_commits == 2
    assert report.unique_commits == 2
    assert report.duplicate_commits == 0
    assert report.root_commits == 1
    assert report.commits_with_binary_files == 1
    assert report.non_ascii_utf8_paths >= 1
    assert report.escaped_octal_paths == 0
    assert report.file_status_distribution["added"] == 3
    assert report.consistency.counts_match is True
    assert report.consistency.head_shas_match is True
    assert report.consistency.artifact_hash_matches is True
    assert report.earliest_author_date_utc is not None
    assert report.latest_author_date_utc is not None
    assert c1 != c2


def test_validator_flags_invalid_records_without_discarding(tmp_path: Path) -> None:
    sha1 = "a" * 40
    bad_jsonl = tmp_path / "bad_commits.jsonl"
    records = [
        "{not valid json",
        json.dumps(
            {
                "repository_id": "bad",
                "commit_sha": sha1,
                "parent_shas": [],
                "author_timestamp_epoch": 1700000000,
                "author_timestamp_iso": "2023-11-14T22:13:20+00:00",
                "committer_timestamp_epoch": 1700000000,
                "committer_timestamp_iso": "2023-11-14T22:13:20+00:00",
                "message": "",
                "changed_files": [
                    {
                        "path": "src/main.py",
                        "previous_path": None,
                        "status": "added",
                        "additions": -5,
                        "deletions": 0,
                        "is_binary": False,
                    }
                ],
            }
        ),
        json.dumps(
            {
                "repository_id": "bad",
                "commit_sha": sha1,  # duplicate SHA
                "parent_shas": ["not-a-sha"],
                "author_timestamp_epoch": None,
                "author_timestamp_iso": "",
                "committer_timestamp_epoch": 1700000000,
                "committer_timestamp_iso": "2023-11-14T22:13:20+00:00",
                "message": "dup commit",
                "changed_files": [
                    {
                        "path": "src/main.py",
                        "previous_path": None,
                        "status": "unknown_status",
                        "additions": 1,
                        "deletions": 0,
                        "is_binary": False,
                    }
                ],
            }
        ),
    ]
    bad_jsonl.write_text("\n".join(records) + "\n", encoding="utf-8")

    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "head_sha": "b" * 40,
                "parameters": {"commit_count": 99},
                "artifacts": [{"sha256": "0" * 64}],
            }
        ),
        encoding="utf-8",
    )

    report = validate_commits_jsonl(bad_jsonl, manifest_path=manifest_path)

    assert report.passed is False
    assert report.total_lines == 3
    assert report.invalid_json_lines == 1
    assert report.valid_json_lines == 2
    assert report.duplicate_commits == 1
    assert report.commits_with_empty_messages == 1
    assert report.commits_with_missing_timestamps == 1
    assert report.consistency.counts_match is False
    assert report.consistency.artifact_hash_matches is False
    codes = {issue.code for issue in report.errors}
    assert "invalid_json" in codes
    assert "duplicate_commit_sha" in codes
    assert "invalid_parent_sha_value" in codes
    assert "negative_or_invalid_line_counts" in codes
    assert "invalid_file_status" in codes
    assert "repository_consistency_mismatch" in codes
