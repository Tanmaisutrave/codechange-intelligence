from __future__ import annotations

import os
from pathlib import Path
import subprocess
import pytest


def git_commit(
    repo_dir: Path,
    message: str,
    *,
    timestamp_iso: str,
) -> str:
    """Stage all changes and create a deterministic timestamped git commit."""
    env = os.environ.copy()
    env["GIT_AUTHOR_DATE"] = timestamp_iso
    env["GIT_COMMITTER_DATE"] = timestamp_iso

    subprocess.run(
        ["git", "add", "-A"],
        cwd=str(repo_dir),
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "commit", "-m", message],
        cwd=str(repo_dir),
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


@pytest.fixture()
def temp_git_repo(tmp_path: Path) -> Path:
    """Create an initialized temporary Git repository with local user config."""
    repo_dir = tmp_path / "sample_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test Engineer"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@codechange.dev"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    return repo_dir


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    """Reset the process-local rate limiter state before each test.

    TestClient requests all appear to come from the same client, so without a
    reset the module-global sliding-window budgets would leak between tests.
    """
    from app.core import api_protection

    api_protection._LIMITERS.clear()
    yield
    api_protection._LIMITERS.clear()
