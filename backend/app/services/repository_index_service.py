"""Read-only repository index & commit listing service over extracted backend datasets."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import threading
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import resolve_safe_subpath, validate_repo_id
from ml.datasets.git_extractor import ChangedFileRecord, ExtractedCommitRecord

_INDEX_LOCK = threading.RLock()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=4)
def _load_indexed_commits(commits_jsonl_str: str) -> list[ExtractedCommitRecord]:
    path = Path(commits_jsonl_str)
    if not path.exists():
        return []
    commits: list[ExtractedCommitRecord] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            changed = [
                ChangedFileRecord(
                    path=str(cf["path"]),
                    previous_path=cf.get("previous_path"),
                    status=str(cf["status"]),
                    additions=int(cf["additions"]),
                    deletions=int(cf["deletions"]),
                    is_binary=bool(cf.get("is_binary", False)),
                )
                for cf in row.get("changed_files", [])
            ]
            commits.append(
                ExtractedCommitRecord(
                    repository_id=str(row["repository_id"]),
                    commit_sha=str(row["commit_sha"]),
                    parent_shas=[str(p) for p in row.get("parent_shas", [])],
                    author_name=str(row.get("author_name") or ""),
                    author_email=str(row.get("author_email") or ""),
                    author_timestamp_epoch=int(row["author_timestamp_epoch"]),
                    author_timestamp_iso=str(row["author_timestamp_iso"]),
                    committer_name=str(row.get("committer_name") or ""),
                    committer_email=str(row.get("committer_email") or ""),
                    committer_timestamp_epoch=int(row["committer_timestamp_epoch"]),
                    committer_timestamp_iso=str(row["committer_timestamp_iso"]),
                    message=str(row.get("message") or ""),
                    changed_files=changed,
                )
            )
    return commits


@lru_cache(maxsize=4)
def _load_indexed_commit_sha_map(
    commits_jsonl_str: str,
) -> dict[str, ExtractedCommitRecord]:
    with _INDEX_LOCK:
        commits = _load_indexed_commits(commits_jsonl_str)
        return {c.commit_sha.lower(): c for c in commits}


@lru_cache(maxsize=4)
def _load_indexed_feature_shas(features_jsonl_str: str) -> set[str]:
    path = Path(features_jsonl_str)
    if not path.exists():
        return set()
    shas: set[str] = set()
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            obj = json.loads(stripped)
            if "commit_sha" in obj:
                shas.add(str(obj["commit_sha"]).lower())
    return shas


def _build_repo_summary(repo_id: str, settings: Settings) -> dict[str, Any]:
    clean_id = validate_repo_id(repo_id)
    raw_dir = resolve_safe_subpath(settings.raw_data_dir, clean_id)
    commits_jsonl = resolve_safe_subpath(raw_dir, "commits.jsonl")
    repo_dir = resolve_safe_subpath(raw_dir, "repo")
    features_jsonl = resolve_safe_subpath(
        settings.processed_data_dir, clean_id, "features", "commit_features.jsonl"
    )

    git_manifest = _read_json_if_exists(
        resolve_safe_subpath(settings.manifests_dir, f"{clean_id}_git_extract.json")
    )
    gh_manifest = _read_json_if_exists(
        resolve_safe_subpath(
            settings.manifests_dir, f"{clean_id}_github_acquisition_manifest.json"
        )
    )
    dq = _read_json_if_exists(
        resolve_safe_subpath(settings.processed_data_dir, f"{clean_id}_data_quality.json")
    )

    commits = _load_indexed_commits(str(commits_jsonl))
    gh_params = (gh_manifest or {}).get("parameters", {})
    repo_meta = gh_params.get("repository_metadata") or {}
    git_params = (git_manifest or {}).get("parameters", {})

    model_ready = (settings.artifacts_dir / "models" / "selected_model_pipeline.joblib").exists()
    earliest_utc = (dq or {}).get("earliest_author_date_utc") or (
        commits[-1].author_timestamp_iso if commits else None
    )
    latest_utc = (dq or {}).get("latest_author_date_utc") or (
        commits[0].author_timestamp_iso if commits else None
    )

    return {
        "repository_id": repo_id,
        "full_name": str(repo_meta.get("full_name") or repo_id),
        "default_branch": repo_meta.get("default_branch") or git_params.get("branch"),
        "head_sha": (git_manifest or {}).get("head_sha")
        or (commits[0].commit_sha if commits else None),
        "commits_count": len(commits),
        "issues_count": (gh_params.get("issues") or {}).get("record_count"),
        "pull_requests_count": (gh_params.get("pull_requests") or {}).get("record_count"),
        "language": repo_meta.get("language"),
        "license_spdx": repo_meta.get("license_spdx"),
        "git_repo_available": repo_dir.exists() and (repo_dir / ".git").exists(),
        "features_indexed": features_jsonl.exists(),
        "model_ready": model_ready,
        "earliest_commit_utc": earliest_utc,
        "latest_commit_utc": latest_utc,
        "extraction_timestamp_utc": (git_manifest or {}).get("generated_at_utc"),
        "mvp_scope_note": (
            "Inference supports repositories already cloned and indexed on the backend; "
            "live remote cloning of arbitrary URLs is not performed per request."
        ),
    }


def list_indexed_repositories(settings: Settings) -> list[dict[str, Any]]:
    """Return metadata for all repositories with extracted commit datasets on backend."""
    if not settings.raw_data_dir.exists():
        return []
    repos: list[dict[str, Any]] = []
    for entry in sorted(settings.raw_data_dir.iterdir()):
        if entry.is_dir() and (entry / "commits.jsonl").exists():
            repos.append(_build_repo_summary(entry.name, settings))
    return repos


def get_indexed_repository(repo_id: str, settings: Settings) -> dict[str, Any]:
    clean_id = validate_repo_id(repo_id)
    raw_dir = resolve_safe_subpath(settings.raw_data_dir, clean_id)
    commits_jsonl = resolve_safe_subpath(raw_dir, "commits.jsonl")
    if not commits_jsonl.exists():
        raise AppError(
            code="repository_not_found",
            message=f"Repository '{clean_id}' is not cloned or indexed on this backend.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _build_repo_summary(clean_id, settings)


def list_repository_commits(
    repo_id: str,
    *,
    settings: Settings,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[dict[str, Any]]]:
    """List extracted commit metadata (never exposes SZZ target labels)."""
    clean_id = validate_repo_id(repo_id)
    raw_dir = resolve_safe_subpath(settings.raw_data_dir, clean_id)
    commits_jsonl = resolve_safe_subpath(raw_dir, "commits.jsonl")
    if not commits_jsonl.exists():
        raise AppError(
            code="repository_not_found",
            message=f"Repository '{clean_id}' is not cloned or indexed on this backend.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    with _INDEX_LOCK:
        commits = _load_indexed_commits(str(commits_jsonl))
        features_jsonl = resolve_safe_subpath(
            settings.processed_data_dir, clean_id, "features", "commit_features.jsonl"
        )
        indexed_shas = _load_indexed_feature_shas(str(features_jsonl))

    q = (search or "").strip().lower()
    if q:
        filtered = [
            c
            for c in commits
            if q in c.commit_sha.lower()
            or q in c.author_name.lower()
            or q in c.message.lower()
        ]
    else:
        filtered = commits

    slice_items = filtered[offset : offset + max(1, min(limit, 200))]
    formatted = [
        {
            "commit_sha": c.commit_sha,
            "short_sha": c.commit_sha[:10],
            "repository_id": c.repository_id,
            "author_name": c.author_name,
            "timestamp_epoch": c.author_timestamp_epoch,
            "timestamp_utc": c.author_timestamp_iso,
            "message_headline": (c.message.splitlines()[0][:140] if c.message else ""),
            "files_changed": len(c.changed_files),
            "additions": sum(max(0, int(cf.additions)) for cf in c.changed_files),
            "deletions": sum(max(0, int(cf.deletions)) for cf in c.changed_files),
            "is_merge_commit": len(c.parent_shas) > 1,
            "features_indexed": c.commit_sha.lower() in indexed_shas,
        }
        for c in slice_items
    ]
    return len(filtered), formatted
