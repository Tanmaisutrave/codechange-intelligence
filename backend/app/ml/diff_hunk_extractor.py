"""Streaming, language-agnostic Git diff hunk extraction for Phase 8.12."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
import subprocess
from typing import Any

_COMMIT_MARKER = "__CCI_HUNK_COMMIT__:"
_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass(slots=True, frozen=True)
class CommitDiffHunkStats:
    commit_sha: str
    diff_hunk_count: int
    avg_diff_hunk_size: float
    max_diff_hunk_size: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_diff_hunk_stats_for_repo(
    repo_dir: Path,
    *,
    rev_range: str | None = None,
    timeout_seconds: int = 180,
) -> dict[str, CommitDiffHunkStats]:
    """Stream ``git log -p --unified=0`` in a single pass and aggregate hunk sizes per commit.

    Uses ``--first-parent`` cleanly so merge commits diff against ``parent_shas[0]``
    consistently with pre-commit AST extraction.
    """
    cmd = [
        "git",
        "log",
        "--first-parent",
        "-m",
        "-p",
        "--unified=0",
        "--no-color",
        f"--format={_COMMIT_MARKER}%H",
    ]
    if rev_range:
        cmd.append(rev_range)

    proc = subprocess.Popen(
        cmd,
        cwd=str(repo_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )

    stats_by_sha: dict[str, CommitDiffHunkStats] = {}
    cur_sha: str | None = None
    hunk_sizes: list[int] = []

    def _flush() -> None:
        if cur_sha is None:
            return
        cnt = len(hunk_sizes)
        if cnt == 0:
            stats_by_sha[cur_sha] = CommitDiffHunkStats(
                commit_sha=cur_sha,
                diff_hunk_count=0,
                avg_diff_hunk_size=0.0,
                max_diff_hunk_size=0,
            )
        else:
            stats_by_sha[cur_sha] = CommitDiffHunkStats(
                commit_sha=cur_sha,
                diff_hunk_count=cnt,
                avg_diff_hunk_size=round(sum(hunk_sizes) / cnt, 6),
                max_diff_hunk_size=max(hunk_sizes),
            )

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if line.startswith(_COMMIT_MARKER):
                _flush()
                cur_sha = line[len(_COMMIT_MARKER) :].strip()
                hunk_sizes = []
                continue
            if cur_sha is not None and line.startswith("@@ "):
                m = _HUNK_HEADER_RE.match(line)
                if m:
                    old_cnt = int(m.group(2)) if m.group(2) is not None else 1
                    new_cnt = int(m.group(4)) if m.group(4) is not None else 1
                    hunk_sizes.append(old_cnt + new_cnt)
        _flush()
        proc.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.wait(timeout=5)
        raise TimeoutError(
            f"Timed out streaming diff hunks in {repo_dir.name} after {timeout_seconds}s"
        ) from exc
    finally:
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    return stats_by_sha


def extract_diff_hunk_stats_for_commit(
    repo_dir: Path,
    commit_sha: str,
    *,
    timeout_seconds: int = 30,
) -> CommitDiffHunkStats:
    """Extract hunk counts/sizes for a single target commit."""
    proc = subprocess.run(
        ["git", "show", "--first-parent", "-m", "-p", "--unified=0", "--no-color", "--format=", commit_sha],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        timeout=timeout_seconds,
    )
    sizes: list[int] = []
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            if line.startswith("@@ "):
                m = _HUNK_HEADER_RE.match(line)
                if m:
                    old_cnt = int(m.group(2)) if m.group(2) is not None else 1
                    new_cnt = int(m.group(4)) if m.group(4) is not None else 1
                    sizes.append(old_cnt + new_cnt)
    cnt = len(sizes)
    return CommitDiffHunkStats(
        commit_sha=commit_sha,
        diff_hunk_count=cnt,
        avg_diff_hunk_size=round(sum(sizes) / cnt, 6) if cnt > 0 else 0.0,
        max_diff_hunk_size=max(sizes) if cnt > 0 else 0,
    )
