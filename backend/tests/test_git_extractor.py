from pathlib import Path
import json
from ml.datasets.git_extractor import (
    clone_or_update_repository,
    extract_commits,
    save_commits_csv,
    save_commits_jsonl,
)
from tests.conftest import git_commit


def test_commit_and_changed_file_extraction(temp_git_repo: Path, tmp_path: Path) -> None:
    # 1. Added file (root commit)
    src_file = temp_git_repo / "app.py"
    src_file.write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    temp_file = temp_git_repo / "obsolete.py"
    temp_file.write_text("x = 1\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: initial commit", timestamp_iso="2025-01-10T10:00:00Z")

    # 2. Modified + Deleted
    src_file.write_text("def greet(name):\n    return f'hi {name}'\n", encoding="utf-8")
    temp_file.unlink()
    c2 = git_commit(temp_git_repo, "refactor: parameterize greet\n\nDetailed line.", timestamp_iso="2025-02-01T12:30:00Z")

    # 3. Renamed file
    renamed_file = temp_git_repo / "greeter.py"
    src_file.rename(renamed_file)
    c3 = git_commit(temp_git_repo, "chore: rename app.py to greeter.py", timestamp_iso="2025-03-01T15:00:00Z")

    # Clone into target directory & test resumable fetch
    clone_dest = tmp_path / "cloned"
    clone_or_update_repository(str(temp_git_repo), clone_dest)
    clone_or_update_repository(str(temp_git_repo), clone_dest)

    commits = extract_commits(clone_dest, repository_id="sample-repo")
    assert len(commits) == 3

    by_sha = {c.commit_sha: c for c in commits}
    assert by_sha[c1].parent_shas == []
    assert by_sha[c2].parent_shas == [c1]
    assert by_sha[c3].parent_shas == [c2]
    assert "Detailed line." in by_sha[c2].message
    assert by_sha[c1].author_timestamp_iso.startswith("2025-01-10T10:00:00")

    c1_files = {f.path: f for f in by_sha[c1].changed_files}
    assert c1_files["app.py"].status == "added"
    assert c1_files["app.py"].additions == 2

    c2_files = {f.path: f for f in by_sha[c2].changed_files}
    assert c2_files["app.py"].status == "modified"
    assert c2_files["app.py"].additions == 2
    assert c2_files["app.py"].deletions == 2
    assert c2_files["obsolete.py"].status == "deleted"

    c3_files = {f.path: f for f in by_sha[c3].changed_files}
    assert c3_files["greeter.py"].status == "renamed"
    assert c3_files["greeter.py"].previous_path == "app.py"

    # Save JSONL and CSV outputs
    jsonl_out = save_commits_jsonl(commits, tmp_path / "out" / "commits.jsonl")
    csv_out = save_commits_csv(commits, tmp_path / "out" / "commits.csv")
    assert jsonl_out.exists()
    assert csv_out.exists()
    rows = [json.loads(line) for line in jsonl_out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 3
