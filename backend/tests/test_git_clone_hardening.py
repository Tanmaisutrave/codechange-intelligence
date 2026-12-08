"""Phase 8.14 Stage 2 (H4) tests: git clone redirect/symlink/DNS/prompt hardening."""

from __future__ import annotations

import socket
import subprocess
from pathlib import Path

import pytest

import ml.datasets.git_extractor as ge
from ml.datasets.git_extractor import (
    GitExtractionError,
    clone_or_update_repository,
    clone_remote_repository_safely,
)

_PUBLIC_ADDRINFO = [
    (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("140.82.121.4", 443))
]


def _private_getaddrinfo(*_args, **_kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]


class _FakeRunRecorder:
    def __init__(self) -> None:
        self.cmd: list[str] | None = None
        self.env: dict[str, str] | None = None

    def __call__(self, cmd, **kwargs):  # noqa: ANN001, ANN202
        if isinstance(cmd, list) and "clone" in cmd:
            self.cmd = cmd
            self.env = kwargs.get("env")
        raise subprocess.TimeoutExpired(cmd="git", timeout=1)


@pytest.fixture()
def public_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ge.socket, "getaddrinfo", lambda *a, **k: _PUBLIC_ADDRINFO)


def test_remote_clone_uses_hardening_flags(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, public_dns) -> None:
    """Remote clones must disable HTTP redirects, symlink checkout, and terminal prompts."""
    recorder = _FakeRunRecorder()
    monkeypatch.setattr(subprocess, "run", recorder)
    dest = tmp_path / "dest"

    with pytest.raises(GitExtractionError, match="timed out"):
        clone_remote_repository_safely(
            "https://github.com/octocat/Hello-World.git",
            dest,
            timeout_seconds=10,
        )
    assert recorder.cmd is not None
    cmd_str = " ".join(recorder.cmd)
    assert "http.followRedirects=false" in cmd_str
    assert "core.symlinks=false" in cmd_str
    assert "protocol.file.allow=never" in cmd_str
    assert "submodule.recurse=false" in cmd_str
    assert recorder.env is not None
    assert recorder.env.get("GIT_TERMINAL_PROMPT") == "0"


def test_dns_rebinding_to_private_ip_is_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A remote host resolving to a private address must be refused before cloning."""
    monkeypatch.setattr(ge.socket, "getaddrinfo", _private_getaddrinfo)
    dest = tmp_path / "rebinding"
    with pytest.raises(GitExtractionError, match="non-public"):
        clone_remote_repository_safely(
            "https://github.com/octocat/Hello-World.git",
            dest,
            timeout_seconds=10,
        )
    assert not dest.exists()


def test_local_test_repo_clone_skips_remote_hardening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Allowed local test-repo clones must not carry remote-only hardening flags."""
    recorder = _FakeRunRecorder()
    monkeypatch.setattr(subprocess, "run", recorder)
    local_repo = tmp_path / "local_repo"
    local_repo.mkdir()

    with pytest.raises(GitExtractionError, match="timed out"):
        clone_remote_repository_safely(
            str(local_repo),
            tmp_path / "dest",
            timeout_seconds=10,
            allow_local_path=True,
        )
    assert recorder.cmd is not None
    cmd_str = " ".join(recorder.cmd)
    assert "http.followRedirects=false" not in cmd_str
    assert "protocol.file.allow=never" not in cmd_str


def test_full_clone_path_also_hardened(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, public_dns) -> None:
    """clone_or_update_repository applies the same hardening for remote sources."""
    recorder = _FakeRunRecorder()
    monkeypatch.setattr(subprocess, "run", recorder)

    with pytest.raises(GitExtractionError, match="timed out"):
        clone_or_update_repository(
            "https://github.com/octocat/Hello-World.git",
            tmp_path / "full",
            allow_local_path=False,
        )
    assert recorder.cmd is not None
    cmd_str = " ".join(recorder.cmd)
    assert "http.followRedirects=false" in cmd_str
    assert "core.symlinks=false" in cmd_str


def test_resolve_safe_subpath_tolerates_windows_extended_prefix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Windows resolve() may return \\?\-prefixed paths; containment must still hold."""
    from app.core.security import resolve_safe_subpath

    base = tmp_path / "data" / "repositories" / "demo-repo"
    base.mkdir(parents=True)

    real_resolve = Path.resolve

    def flaky_resolve(self: Path, *args, **kwargs):  # noqa: ANN001, ANN202
        out = real_resolve(self, *args, **kwargs)
        # Emulate the intermittently-observed Windows behavior.
        return Path("\\\\?\\" + str(out))

    monkeypatch.setattr(Path, "resolve", flaky_resolve)
    resolved = resolve_safe_subpath(base, "commits.jsonl")
    # The normalization must yield a plain (non-extended) path under base.
    assert not str(resolved).startswith("\\\\?\\")
    assert resolved.is_relative_to(base)
    assert resolved == base / "commits.jsonl"
