from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import tempfile
from typing import Literal
from urllib.parse import urlparse

from app.core.security import (
    redact_sensitive_text,
    validate_git_ref_or_range,
    validate_git_remote_url,
)

FileStatus = Literal["added", "modified", "deleted", "renamed"]


class GitExtractionError(RuntimeError):
    """Raised when a Git command or repository extraction fails."""


# Hardening flags applied to every remote clone (H4):
# - http.followRedirects=false blocks HTTP redirect-based allowlist bypass.
# - core.symlinks=false prevents symlink materialization into the checkout,
#   eliminating filesystem-escape via crafted symlinked paths.
_REMOTE_HARDENING_ARGS = [
    "-c",
    "http.followRedirects=false",
    "-c",
    "core.symlinks=false",
]

# Never prompt for credentials in subprocesses; fail fast instead of hanging.
_GIT_SUBPROCESS_ENV = {"GIT_TERMINAL_PROMPT": "0"}


def _assert_remote_host_is_public(url: str) -> None:
    """Reject remote hosts that resolve to private/loopback addresses (DNS rebinding guard).

    Resolution failures are tolerated (git will surface them); a successful
    resolution to a private, loopback, link-local, or reserved address is a
    hard failure.
    """
    hostname = (urlparse(url).hostname or "").strip().lower()
    if not hostname:
        raise GitExtractionError("Remote Git URL is missing a hostname.")
    try:
        addrinfos = socket.getaddrinfo(
            hostname, 443, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM
        )
    except (socket.gaierror, OSError):
        return  # Unresolvable here; let git produce the authoritative error.
    for addrinfo in addrinfos:
        try:
            ip_obj = ipaddress.ip_address(addrinfo[4][0])
        except ValueError:
            continue
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            raise GitExtractionError(
                f"Remote Git host '{hostname}' resolves to a non-public address "
                f"({ip_obj}); refusing to clone."
            )


@dataclass(slots=True)
class ChangedFileRecord:
    path: str
    previous_path: str | None
    status: FileStatus
    additions: int
    deletions: int
    is_binary: bool = False


@dataclass(slots=True)
class ExtractedCommitRecord:
    repository_id: str
    commit_sha: str
    parent_shas: list[str]
    author_name: str
    author_email: str
    author_timestamp_epoch: int
    author_timestamp_iso: str
    committer_name: str
    committer_email: str
    committer_timestamp_epoch: int
    committer_timestamp_iso: str
    message: str
    changed_files: list[ChangedFileRecord]


_RECORD_START = "__CCI_COMMIT_START__"
_FIELD_SEP = "__CCI_FIELD__"
_MSG_END = "__CCI_MSG_END__"
_RENAME_BRACE_RE = re.compile(r"^(.*)\{(.*) => (.*)\}(.*)$")


def _run_git(
    args: list[str],
    cwd: Path | None = None,
    *,
    timeout_seconds: int = 120,
    env: dict[str, str] | None = None,
) -> str:
    """Execute a git subprocess safely without shell interpolation or hangs."""
    cmd = ["git", *args]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            timeout=timeout_seconds,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitExtractionError(
            f"Git command timed out after {timeout_seconds}s: {' '.join(cmd[:4])}"
        ) from exc
    if proc.returncode != 0:
        raise GitExtractionError(
            f"Git command failed ({' '.join(cmd[:4])}): {proc.stderr.strip()}"
        )
    return proc.stdout


def is_valid_git_repo(repo_dir: Path) -> bool:
    """Return True if repo_dir is an existing Git working tree or bare repository."""
    if not repo_dir.exists():
        return False
    for flag in ("--is-inside-work-tree", "--is-bare-repository"):
        try:
            proc = subprocess.run(
                ["git", "rev-parse", flag],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            return False
        if proc.returncode == 0 and proc.stdout.strip() == "true":
            return True
    return False


def clone_or_update_repository(
    repo_url: str,
    target_dir: Path,
    *,
    bare: bool = False,
    allow_local_path: bool = True,
) -> Path:
    """Clone a repository with full history, or fetch updates if already cloned."""
    clean_source = (repo_url or "").strip()
    if not clean_source or clean_source.startswith("-"):
        raise GitExtractionError("Invalid Git repository source.")

    if "://" in clean_source or "@" in clean_source:
        clean_source = validate_git_remote_url(clean_source)
    else:
        local_candidate = Path(clean_source)
        if not allow_local_path or not local_candidate.exists():
            clean_source = validate_git_remote_url(clean_source)

    target_dir.parent.mkdir(parents=True, exist_ok=True)
    if is_valid_git_repo(target_dir):
        _run_git(["fetch", "--all", "--prune"], cwd=target_dir, timeout_seconds=180)
        return target_dir

    if target_dir.exists() and any(target_dir.iterdir()):
        raise GitExtractionError(
            f"Target directory '{target_dir}' exists and is not a valid Git repository."
        )

    is_remote = "://" in clean_source or "@" in clean_source
    if is_remote:
        _assert_remote_host_is_public(clean_source)

    clone_args = ["clone"]
    if is_remote:
        clone_args = [*_REMOTE_HARDENING_ARGS, *clone_args]
    if bare:
        clone_args.append("--mirror")
    clone_args.extend(["--", clean_source, str(target_dir)])
    _run_git(
        clone_args,
        timeout_seconds=300,
        env={**os.environ, **_GIT_SUBPROCESS_ENV},
    )
    return target_dir


def safe_remove_managed_dir(
    target_dir: Path,
    *,
    allowed_parent: Path | None = None,
) -> None:
    """Safely remove a managed clone directory, handling Windows read-only Git objects.

    Refuses symlinks, shallow system roots, and any path outside ``allowed_parent`` so
    parent directories or unrelated repositories can never be deleted.
    """
    if not target_dir.exists() and not target_dir.is_symlink():
        return

    if target_dir.is_symlink():
        raise GitExtractionError(
            f"Refusing to remove symlinked clone path '{target_dir.name}'."
        )

    resolved_target = target_dir.resolve()
    if len(resolved_target.parts) <= 2:
        raise GitExtractionError(
            f"Refusing to remove shallow root path '{resolved_target}'."
        )

    if allowed_parent is not None:
        resolved_parent = allowed_parent.resolve()
        if resolved_target == resolved_parent or not resolved_target.is_relative_to(resolved_parent):
            raise GitExtractionError(
                f"Refusing to remove directory outside managed parent '{resolved_parent.name}'."
            )

    def _onexc(func, path_str: str, exc: BaseException) -> None:
        if isinstance(exc, PermissionError):
            try:
                os.chmod(path_str, stat.S_IWRITE | stat.S_IREAD)
                parent_dir = os.path.dirname(path_str)
                if parent_dir:
                    os.chmod(parent_dir, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
            except OSError:
                pass
            func(path_str)
            return
        raise exc

    try:
        shutil.rmtree(target_dir, onexc=_onexc)
    except OSError as exc:
        raise GitExtractionError(
            f"Unable to clean existing repository directory '{target_dir.name}': {exc}"
        ) from exc

    if target_dir.exists():
        raise GitExtractionError(
            f"Existing repository directory '{target_dir.name}' remained non-empty after cleanup."
        )


def _normalize_git_source_for_compare(url: str) -> str:
    clean = (url or "").strip().rstrip("/")
    if clean.lower().endswith(".git"):
        clean = clean[:-4]
    parsed = urlparse(clean)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path}".rstrip("/")
    try:
        return str(Path(clean).resolve()).lower()
    except OSError:
        return clean.lower()


def _resolve_clone_source(repo_url: str, *, allow_local_path: bool) -> tuple[str, bool]:
    clean_source = (repo_url or "").strip()
    if not clean_source or clean_source.startswith("-"):
        raise GitExtractionError("Invalid Git repository source.")

    if "://" in clean_source or "@" in clean_source:
        return validate_git_remote_url(clean_source), False

    local_candidate = Path(clean_source)
    if allow_local_path and local_candidate.exists():
        return str(local_candidate.resolve()), True
    return validate_git_remote_url(clean_source), False


def clone_remote_repository_safely(
    repo_url: str,
    target_dir: Path,
    *,
    depth: int = 500,
    branch: str | None = None,
    timeout_seconds: int = 180,
    allow_local_path: bool = False,
    allowed_parent: Path | None = None,
) -> Path:
    """Safely clone an external repository without hooks, submodules, or credential leaks."""
    clean_source, is_local_source = _resolve_clone_source(
        repo_url, allow_local_path=allow_local_path
    )
    safe_branch = validate_git_ref_or_range(branch) if branch else None

    if not is_local_source:
        _assert_remote_host_is_public(clean_source)

    if target_dir.exists() or target_dir.is_symlink():
        safe_remove_managed_dir(target_dir, allowed_parent=allowed_parent)
    target_dir.parent.mkdir(parents=True, exist_ok=True)

    try:
        with tempfile.TemporaryDirectory() as empty_hooks_dir:
            cmd = [
                "git",
                "-c",
                f"core.hooksPath={empty_hooks_dir}",
                "-c",
                "submodule.recurse=false",
            ]
            if not is_local_source:
                cmd.extend(["-c", "protocol.file.allow=never"])
                cmd.extend(_REMOTE_HARDENING_ARGS)
            cmd.append("clone")
            if depth > 0:
                cmd.extend(["--depth", str(int(depth)), "--no-single-branch" if not safe_branch else "--single-branch"])
            if safe_branch:
                cmd.extend(["--branch", safe_branch])
            if is_local_source:
                cmd.append("--no-local")
            cmd.extend(["--", clean_source, str(target_dir)])

            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
                timeout=max(10, int(timeout_seconds)),
                env={**os.environ, **_GIT_SUBPROCESS_ENV},
            )
            if proc.returncode != 0:
                try:
                    safe_remove_managed_dir(target_dir, allowed_parent=allowed_parent)
                except GitExtractionError:
                    pass
                err_msg = redact_sensitive_text(proc.stderr.strip() or "Git clone failed.")
                raise GitExtractionError(f"Repository clone failed: {err_msg}")
    except subprocess.TimeoutExpired as exc:
        try:
            safe_remove_managed_dir(target_dir, allowed_parent=allowed_parent)
        except GitExtractionError:
            pass
        raise GitExtractionError(
            f"Repository clone timed out after {timeout_seconds}s."
        ) from exc

    if not is_valid_git_repo(target_dir):
        try:
            safe_remove_managed_dir(target_dir, allowed_parent=allowed_parent)
        except GitExtractionError:
            pass
        raise GitExtractionError("Cloned path did not yield a valid Git repository.")

    return target_dir


def update_or_clone_repository_safely(
    repo_url: str,
    target_dir: Path,
    *,
    depth: int = 500,
    branch: str | None = None,
    timeout_seconds: int = 180,
    allow_local_path: bool = False,
    allowed_parent: Path | None = None,
) -> Path:
    """Update an existing valid clone via fetch+checkout, or clean invalid state and clone."""
    clean_source, is_local_source = _resolve_clone_source(
        repo_url, allow_local_path=allow_local_path
    )
    safe_branch = validate_git_ref_or_range(branch) if branch else None

    if not is_local_source:
        _assert_remote_host_is_public(clean_source)

    can_reuse = (
        target_dir.exists()
        and not target_dir.is_symlink()
        and is_valid_git_repo(target_dir)
    )
    if can_reuse:
        origin_matches = False
        try:
            origin_url = _run_git(
                ["remote", "get-url", "origin"],
                cwd=target_dir,
                timeout_seconds=15,
                env={**os.environ, **_GIT_SUBPROCESS_ENV},
            ).strip()
            origin_matches = _normalize_git_source_for_compare(
                origin_url
            ) == _normalize_git_source_for_compare(clean_source)
        except GitExtractionError:
            origin_matches = False

        if origin_matches:
            try:
                with tempfile.TemporaryDirectory() as empty_hooks_dir:
                    base_cfg = [
                        "git",
                        "-c",
                        f"core.hooksPath={empty_hooks_dir}",
                        "-c",
                        "submodule.recurse=false",
                    ]
                    if not is_local_source:
                        base_cfg.extend(["-c", "protocol.file.allow=never"])
                        base_cfg.extend(_REMOTE_HARDENING_ARGS)

                    fetch_cmd = [*base_cfg, "fetch", "--prune"]
                    if depth > 0:
                        fetch_cmd.extend(["--depth", str(int(depth))])
                    if safe_branch:
                        fetch_cmd.extend(
                            [
                                "origin",
                                f"+refs/heads/{safe_branch}:refs/remotes/origin/{safe_branch}",
                            ]
                        )
                    else:
                        fetch_cmd.append("origin")

                    fetch_proc = subprocess.run(
                        fetch_cmd,
                        cwd=str(target_dir),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        shell=False,
                        timeout=max(10, int(timeout_seconds)),
                        env={**os.environ, **_GIT_SUBPROCESS_ENV},
                    )
                    if fetch_proc.returncode == 0:
                        target_branch = safe_branch
                        if not target_branch:
                            sym_proc = subprocess.run(
                                ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                                cwd=str(target_dir),
                                capture_output=True,
                                text=True,
                                shell=False,
                                timeout=15,
                            )
                            if sym_proc.returncode == 0 and sym_proc.stdout.strip():
                                ref = sym_proc.stdout.strip()
                                target_branch = ref.removeprefix("origin/")
                            else:
                                target_branch = get_default_branch(target_dir)

                        safe_target_branch = validate_git_ref_or_range(target_branch)
                        checkout_targets = [
                            f"origin/{safe_target_branch}",
                            "FETCH_HEAD",
                        ]
                        checked_out = False
                        for target_ref in checkout_targets:
                            chk = subprocess.run(
                                [
                                    *base_cfg,
                                    "checkout",
                                    "-f",
                                    "-B",
                                    safe_target_branch,
                                    target_ref,
                                ],
                                cwd=str(target_dir),
                                capture_output=True,
                                text=True,
                                encoding="utf-8",
                                errors="replace",
                                shell=False,
                                timeout=30,
                                env={**os.environ, **_GIT_SUBPROCESS_ENV},
                            )
                            if chk.returncode == 0:
                                checked_out = True
                                break

                        if checked_out and is_valid_git_repo(target_dir):
                            _ = get_repository_head_sha(target_dir)
                            return target_dir
            except subprocess.TimeoutExpired as exc:
                # Re-index fetch timed out; leave message clear rather than silently succeeding
                raise GitExtractionError(
                    f"Repository fetch timed out after {timeout_seconds}s."
                ) from exc
            except GitExtractionError:
                pass

    # Incomplete, corrupted, mismatched, or un-updatable clone: remove safely & fresh-clone
    return clone_remote_repository_safely(
        repo_url,
        target_dir,
        depth=depth,
        branch=branch,
        timeout_seconds=timeout_seconds,
        allow_local_path=allow_local_path,
        allowed_parent=allowed_parent,
    )


def get_repository_head_sha(repo_dir: Path, ref: str = "HEAD") -> str:
    """Resolve the full 40-character SHA of ref."""
    safe_ref = validate_git_ref_or_range(ref)
    return _run_git(["rev-parse", "--verify", safe_ref], cwd=repo_dir, timeout_seconds=15).strip()


def get_default_branch(repo_dir: Path) -> str:
    """Determine default branch name from symbolic HEAD or fallback branches."""
    try:
        proc = subprocess.run(
            ["git", "symbolic-ref", "--short", "HEAD"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
        )
    except subprocess.TimeoutExpired:
        return "main"
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return "main"


def _epoch_to_iso_utc(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


def _map_raw_status(code: str) -> FileStatus:
    lead = code[0].upper() if code else "M"
    if lead == "A":
        return "added"
    if lead == "D":
        return "deleted"
    if lead == "R":
        return "renamed"
    return "modified"


def _normalize_numstat_path(raw_path: str) -> str:
    """Convert git numstat rename syntax `a/{old => new}/b` to destination `a/new/b`."""
    if " => " not in raw_path:
        return raw_path
    brace_match = _RENAME_BRACE_RE.match(raw_path)
    if brace_match:
        prefix, _old_part, new_part, suffix = brace_match.groups()
        joined = f"{prefix}{new_part}{suffix}"
        return re.sub(r"//+", "/", joined).strip("/") if raw_path.startswith("/") is False else re.sub(r"//+", "/", joined)
    return raw_path.split(" => ")[-1]


def _parse_commit_block(block: str, repository_id: str) -> ExtractedCommitRecord | None:
    if not block.strip():
        return None
    if _MSG_END not in block:
        return None

    header_and_msg, files_section = block.split(_MSG_END, 1)
    parts = header_and_msg.split(_FIELD_SEP, 8)
    if len(parts) != 9:
        return None

    (
        commit_sha,
        parents_raw,
        author_name,
        author_email,
        author_epoch_str,
        committer_name,
        committer_email,
        committer_epoch_str,
        message,
    ) = parts

    commit_sha = commit_sha.strip()
    parent_shas = [p for p in parents_raw.strip().split() if p]
    author_epoch = int(author_epoch_str.strip())
    committer_epoch = int(committer_epoch_str.strip())

    raw_statuses: dict[str, tuple[FileStatus, str | None]] = {}
    numstat_counts: dict[str, tuple[int, int, bool]] = {}

    for line in files_section.splitlines():
        line = line.rstrip("\r")
        if not line:
            continue
        if line.startswith(":"):
            # Format: :old_mode new_mode old_sha new_sha STATUS\tpath[\tnew_path]
            meta_and_paths = line.split("\t")
            status_token = meta_and_paths[0].split()[-1]
            mapped_status = _map_raw_status(status_token)
            if mapped_status == "renamed" and len(meta_and_paths) >= 3:
                old_path = meta_and_paths[1]
                new_path = meta_and_paths[2]
                raw_statuses[new_path] = (mapped_status, old_path)
            elif len(meta_and_paths) >= 2:
                file_path = meta_and_paths[1]
                raw_statuses[file_path] = (mapped_status, None)
        else:
            cols = line.split("\t")
            if len(cols) >= 3:
                adds_raw, dels_raw = cols[0], cols[1]
                path_token = "\t".join(cols[2:])
                norm_path = _normalize_numstat_path(path_token)
                is_binary = adds_raw == "-" or dels_raw == "-"
                additions = 0 if is_binary else int(adds_raw)
                deletions = 0 if is_binary else int(dels_raw)
                numstat_counts[norm_path] = (additions, deletions, is_binary)

    changed_files: list[ChangedFileRecord] = []
    seen_paths: set[str] = set()

    for path, (status_val, prev_path) in raw_statuses.items():
        adds, dels, is_bin = numstat_counts.get(path, (0, 0, False))
        changed_files.append(
            ChangedFileRecord(
                path=path,
                previous_path=prev_path,
                status=status_val,
                additions=adds,
                deletions=dels,
                is_binary=is_bin,
            )
        )
        seen_paths.add(path)

    for path, (adds, dels, is_bin) in numstat_counts.items():
        if path not in seen_paths:
            changed_files.append(
                ChangedFileRecord(
                    path=path,
                    previous_path=None,
                    status="modified",
                    additions=adds,
                    deletions=dels,
                    is_binary=is_bin,
                )
            )

    return ExtractedCommitRecord(
        repository_id=repository_id,
        commit_sha=commit_sha,
        parent_shas=parent_shas,
        author_name=author_name.strip(),
        author_email=author_email.strip(),
        author_timestamp_epoch=author_epoch,
        author_timestamp_iso=_epoch_to_iso_utc(author_epoch),
        committer_name=committer_name.strip(),
        committer_email=committer_email.strip(),
        committer_timestamp_epoch=committer_epoch,
        committer_timestamp_iso=_epoch_to_iso_utc(committer_epoch),
        message=message.strip(),
        changed_files=changed_files,
    )


def extract_commits(
    repo_dir: Path,
    *,
    repository_id: str,
    branch: str | None = None,
    max_commits: int | None = None,
    rev_range: str | None = None,
) -> list[ExtractedCommitRecord]:
    """Extract full commit history, metadata, and file-level diff stats."""
    if not is_valid_git_repo(repo_dir):
        raise GitExtractionError(f"'{repo_dir}' is not a valid Git repository.")

    fmt = (
        f"{_RECORD_START}"
        f"%H{_FIELD_SEP}"
        f"%P{_FIELD_SEP}"
        f"%an{_FIELD_SEP}"
        f"%ae{_FIELD_SEP}"
        f"%at{_FIELD_SEP}"
        f"%cn{_FIELD_SEP}"
        f"%ce{_FIELD_SEP}"
        f"%ct{_FIELD_SEP}"
        f"%B{_MSG_END}"
    )

    args = [
        "-c",
        "core.quotepath=false",
        "log",
        "--root",
        "-M",
        "--raw",
        "--numstat",
        f"--format={fmt}",
    ]
    if max_commits is not None and max_commits > 0:
        args.extend(["-n", str(max_commits)])
    if rev_range:
        args.append(validate_git_ref_or_range(rev_range))
    elif branch:
        args.append(validate_git_ref_or_range(branch))

    raw_output = _run_git(args, cwd=repo_dir)
    blocks = raw_output.split(_RECORD_START)
    records: list[ExtractedCommitRecord] = []
    for block in blocks:
        parsed = _parse_commit_block(block, repository_id=repository_id)
        if parsed is not None:
            records.append(parsed)
    return records


def save_commits_jsonl(records: list[ExtractedCommitRecord], output_path: Path) -> Path:
    """Write extracted commit records to JSONL."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(asdict(rec)) + "\n")
    return output_path


def save_commits_csv(records: list[ExtractedCommitRecord], output_path: Path) -> Path:
    """Write commit-level summary rows (with serialized file list) to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "repository_id",
        "commit_sha",
        "parent_shas",
        "author_name",
        "author_email",
        "author_timestamp_epoch",
        "author_timestamp_iso",
        "committer_name",
        "committer_email",
        "committer_timestamp_epoch",
        "committer_timestamp_iso",
        "message",
        "files_changed_count",
        "total_additions",
        "total_deletions",
        "changed_files_json",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "repository_id": rec.repository_id,
                    "commit_sha": rec.commit_sha,
                    "parent_shas": ";".join(rec.parent_shas),
                    "author_name": rec.author_name,
                    "author_email": rec.author_email,
                    "author_timestamp_epoch": rec.author_timestamp_epoch,
                    "author_timestamp_iso": rec.author_timestamp_iso,
                    "committer_name": rec.committer_name,
                    "committer_email": rec.committer_email,
                    "committer_timestamp_epoch": rec.committer_timestamp_epoch,
                    "committer_timestamp_iso": rec.committer_timestamp_iso,
                    "message": rec.message,
                    "files_changed_count": len(rec.changed_files),
                    "total_additions": sum(f.additions for f in rec.changed_files),
                    "total_deletions": sum(f.deletions for f in rec.changed_files),
                    "changed_files_json": json.dumps(
                        [asdict(f) for f in rec.changed_files]
                    ),
                }
            )
    return output_path
