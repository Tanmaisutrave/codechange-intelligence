"""Security validation helpers for repository IDs, SHAs, paths, Git refs/URLs, and CORS."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlparse

from fastapi import status

from app.core.exceptions import AppError

_REPO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_OWNER_OR_REPO_SEGMENT_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,62}[A-Za-z0-9])?$")
_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_SHA_PREFIX_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_GIT_REF_DISALLOWED_RE = re.compile(r"[\s\x00-\x1f\x7f~^:?*\[\\]")
_TOKEN_REDACT_RE = re.compile(
    r"(gh[pousr]_[A-Za-z0-9_]{8,}|github_pat_[A-Za-z0-9_]{10,}|Bearer\s+[A-Za-z0-9._\-+=]+)",
    re.IGNORECASE,
)


def validate_repo_id(repo_id: str) -> str:
    """Validate repository_id against path traversal and unsafe characters."""
    clean = (repo_id or "").strip()
    if (
        not clean
        or ".." in clean
        or "/" in clean
        or "\\" in clean
        or not _REPO_ID_RE.match(clean)
    ):
        raise AppError(
            code="invalid_repository_id",
            message=(
                "Repository identifier must be 1–64 alphanumeric, dot, underscore, "
                "or hyphen characters without path separators or '..'."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return clean


def _strip_windows_extended_prefix(path: Path) -> Path:
    """Normalize a Windows extended-length path (\\\\?\\C:\\...) to a plain path.

    ``Path.resolve()`` on Windows can intermittently return ``\\\\?\\``-prefixed
    final paths (depending on which components exist at resolution time). Those
    prefixes break pure-string containment checks, so both sides of the
    traversal comparison are normalized first.
    """
    text = str(path)
    if text.startswith("\\\\?\\UNC\\"):
        return Path("\\\\" + text[8:])
    if text.startswith("\\\\?\\"):
        return Path(text[4:])
    return path


def resolve_safe_subpath(base_dir: Path, *parts: str) -> Path:
    """Resolve a path under base_dir and block any directory traversal."""
    base_resolved = _strip_windows_extended_prefix(base_dir.resolve())
    candidate = _strip_windows_extended_prefix(
        base_resolved.joinpath(*parts).resolve()
    )
    if candidate != base_resolved and not candidate.is_relative_to(base_resolved):
        raise AppError(
            code="invalid_path",
            message="Requested path resolves outside the allowed directory.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return candidate


def validate_commit_sha(commit_sha: str, *, require_full_40: bool = False) -> str:
    """Normalize and validate commit SHA syntax (40 hex or 7–40 hex prefix)."""
    clean = (commit_sha or "").strip().lower()
    pattern = _SHA40_RE if require_full_40 else _SHA_PREFIX_RE
    if not clean or clean.startswith("-") or not pattern.match(clean):
        msg = (
            "Commit SHA must be a valid 40-character hexadecimal string."
            if require_full_40
            else "Commit SHA must be a hexadecimal SHA (7 to 40 characters)."
        )
        raise AppError(
            code="invalid_commit_sha",
            message=msg,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return clean


def validate_git_ref_or_range(value: str) -> str:
    """Validate a Git branch name, commit ref, or rev-range against flag injection."""
    clean = (value or "").strip()
    if (
        not clean
        or clean.startswith("-")
        or clean.startswith("/")
        or clean.endswith("/")
        or "@{" in clean
        or _GIT_REF_DISALLOWED_RE.search(clean)
    ):
        raise ValueError(f"Invalid or unsafe Git reference/range: {value!r}")
    return clean


def validate_git_remote_url(url: str) -> str:
    """Validate remote Git clone URLs against SSRF, local file access, and CLI flag injection."""
    clean = (url or "").strip()
    if not clean or clean.startswith("-") or any(ch.isspace() for ch in clean):
        raise ValueError("Git remote URL must be a clean, non-empty HTTPS URL.")

    parsed = urlparse(clean)
    if parsed.scheme.lower() != "https":
        raise ValueError(
            f"Unsupported Git remote URL scheme '{parsed.scheme}'; only HTTPS is allowed."
        )
    if parsed.username or parsed.password:
        raise ValueError("Embedded credentials in Git remote URLs are disallowed.")
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or hostname in {"localhost", "localhost.localdomain"}:
        raise ValueError("Localhost Git remote URLs are disallowed.")

    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None and (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    ):
        raise ValueError("Private, loopback, or link-local IP addresses are disallowed.")

    return clean


def validate_supported_git_hosting_url(
    url: str,
    *,
    allowed_hosts: Sequence[str] = ("github.com",),
) -> tuple[str, str, str, str]:
    """Validate an HTTPS repository URL on an allowed Git host.

    Returns ``(canonical_clone_url, full_name, normalized_repo_id, host)``.
    """
    try:
        clean_url = validate_git_remote_url(url)
    except ValueError as exc:
        raise AppError(
            code="invalid_repository_url",
            message=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    parsed = urlparse(clean_url)
    if parsed.query or parsed.fragment or parsed.params:
        raise AppError(
            code="invalid_repository_url",
            message="Repository URL must not contain query parameters or fragments.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if parsed.port not in (None, 443):
        raise AppError(
            code="invalid_repository_url",
            message="Repository URL must use default HTTPS port 443.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    host = (parsed.hostname or "").strip().lower()
    allowed = {h.strip().lower() for h in allowed_hosts if h.strip()}
    if host not in allowed:
        raise AppError(
            code="unsupported_git_host",
            message=(
                f"Git host '{host}' is not in the supported allowlist: "
                f"{', '.join(sorted(allowed))}."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    raw_segments = [seg for seg in parsed.path.split("/") if seg]
    if len(raw_segments) != 2:
        raise AppError(
            code="invalid_repository_url",
            message=(
                "Repository URL must match https://<host>/<owner>/<repository>."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    owner = raw_segments[0]
    repo_raw = raw_segments[1]
    repo_name = repo_raw[:-4] if repo_raw.lower().endswith(".git") else repo_raw

    for seg in (owner, repo_name):
        if (
            not seg
            or ".." in seg
            or not _OWNER_OR_REPO_SEGMENT_RE.match(seg)
        ):
            raise AppError(
                code="invalid_repository_url",
                message="Repository owner and name contain invalid characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    canonical_url = f"https://{host}/{owner}/{repo_name}.git"
    full_name = f"{owner}/{repo_name}"
    raw_slug = re.sub(r"[^a-z0-9._-]+", "-", f"{owner.lower()}-{repo_name.lower()}").strip(".-_")
    repo_id = validate_repo_id(raw_slug[:64])
    return canonical_url, full_name, repo_id, host


def parse_cors_origins(raw: Any) -> list[str]:
    """Parse and validate explicit CORS origins, rejecting wildcard '*'."""
    if isinstance(raw, str):
        items = [part.strip().rstrip("/") for part in raw.split(",") if part.strip()]
    elif isinstance(raw, list):
        items = [str(part).strip().rstrip("/") for part in raw if str(part).strip()]
    else:
        raise ValueError("cors_origins must be a list of origin URLs or comma-separated string.")

    validated: list[str] = []
    for origin in items:
        if origin == "*":
            raise ValueError("Wildcard '*' CORS origin is disallowed in production hardening.")
        parsed = urlparse(origin)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"Invalid CORS origin URL: {origin!r}")
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError(f"CORS origin must not include path, query, or fragment: {origin!r}")
        validated.append(f"{parsed.scheme.lower()}://{parsed.netloc}")
    return validated


def redact_sensitive_text(text: str) -> str:
    """Mask potential GitHub PATs or Bearer tokens from diagnostic logs."""
    return _TOKEN_REDACT_RE.sub("[REDACTED_TOKEN]", text)
