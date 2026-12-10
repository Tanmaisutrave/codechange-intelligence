"""Unified read-only repository index and path resolver across baseline and onboarded repos."""

from __future__ import annotations

from dataclasses import dataclass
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
from storage.repository_registry import RepositoryRegistry

_INDEX_LOCK = threading.RLock()

EXPERIMENTAL_DOMAIN_WARNING = (
    "Experimental cross-repository mode: active Random Forest model was trained solely "
    "on fastapi/fastapi commit history and has not been validated across external repositories."
)


@dataclass(slots=True)
class ResolvedRepositoryPaths:
    repository_id: str
    source_type: str
    is_baseline_corpus: bool
    indexing_status: str
    repo_root: Path
    repo_dir: Path
    commits_jsonl: Path
    features_jsonl: Path
    proc_dir: Path
    manifests_dir: Path
    registry_entry: dict[str, Any] | None = None


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=16)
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


@lru_cache(maxsize=16)
def _load_indexed_commit_sha_map(
    commits_jsonl_str: str,
) -> dict[str, ExtractedCommitRecord]:
    with _INDEX_LOCK:
        commits = _load_indexed_commits(commits_jsonl_str)
        return {c.commit_sha.lower(): c for c in commits}


@lru_cache(maxsize=16)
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


def clear_repository_index_caches() -> None:
    """Clear in-memory commit and feature SHA caches after onboarding/re-indexing."""
    with _INDEX_LOCK:
        _load_indexed_commits.cache_clear()
        _load_indexed_commit_sha_map.cache_clear()
        _load_indexed_feature_shas.cache_clear()


def resolve_repository_paths(
    repo_id: str, settings: Settings
) -> ResolvedRepositoryPaths:
    """Resolve safe directory layout for either a baseline corpus or onboarded repository."""
    clean_id = validate_repo_id(repo_id)

    baseline_root = resolve_safe_subpath(settings.raw_data_dir, clean_id)
    baseline_commits = resolve_safe_subpath(baseline_root, "commits.jsonl")
    if baseline_commits.exists():
        proc_dir = resolve_safe_subpath(settings.processed_data_dir, clean_id)
        return ResolvedRepositoryPaths(
            repository_id=clean_id,
            source_type="baseline_corpus",
            is_baseline_corpus=True,
            indexing_status="ready",
            repo_root=baseline_root,
            repo_dir=resolve_safe_subpath(baseline_root, "repo"),
            commits_jsonl=baseline_commits,
            features_jsonl=resolve_safe_subpath(
                proc_dir, "features", "commit_features.jsonl"
            ),
            proc_dir=proc_dir,
            manifests_dir=settings.manifests_dir,
            registry_entry=None,
        )

    registry = RepositoryRegistry(settings.repositories_dir)
    entry = registry.get_entry(clean_id)
    if entry is not None:
        repo_root = resolve_safe_subpath(settings.repositories_dir, clean_id)
        return ResolvedRepositoryPaths(
            repository_id=clean_id,
            source_type="onboarded_https",
            is_baseline_corpus=False,
            indexing_status=str(entry.get("indexing_status") or "pending"),
            repo_root=repo_root,
            repo_dir=resolve_safe_subpath(repo_root, "repo"),
            commits_jsonl=resolve_safe_subpath(repo_root, "commits.jsonl"),
            features_jsonl=resolve_safe_subpath(
                repo_root, "features", "commit_features.jsonl"
            ),
            proc_dir=repo_root,
            manifests_dir=resolve_safe_subpath(repo_root, "manifests"),
            registry_entry=entry,
        )

    raise AppError(
        code="repository_not_found",
        message=f"Repository '{clean_id}' is not registered or indexed on this backend.",
        status_code=status.HTTP_404_NOT_FOUND,
    )


def build_domain_warning(
    *,
    is_baseline_corpus: bool,
    feature_availability: dict[str, Any] | None = None,
) -> str | None:
    if is_baseline_corpus:
        return None
    warning = EXPERIMENTAL_DOMAIN_WARNING
    if feature_availability:
        py_ratio = feature_availability.get("python_ast_coverage_ratio")
        if isinstance(py_ratio, (int, float)) and py_ratio == 0:
            warning += (
                " Repository has 0% Python AST coverage; AST complexity inputs "
                "default cleanly to null without fabricated metrics."
            )
    return warning


def _build_baseline_repo_summary(
    paths: ResolvedRepositoryPaths, settings: Settings
) -> dict[str, Any]:
    clean_id = paths.repository_id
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

    with _INDEX_LOCK:
        commits = _load_indexed_commits(str(paths.commits_jsonl))
    gh_params = (gh_manifest or {}).get("parameters", {})
    repo_meta = gh_params.get("repository_metadata") or {}
    git_params = (git_manifest or {}).get("parameters", {})

    model_ready = (
        settings.artifacts_dir / "models" / "selected_model_pipeline.joblib"
    ).exists()
    earliest_utc = (dq or {}).get("earliest_author_date_utc") or (
        commits[-1].author_timestamp_iso if commits else None
    )
    latest_utc = (dq or {}).get("latest_author_date_utc") or (
        commits[0].author_timestamp_iso if commits else None
    )

    return {
        "repository_id": clean_id,
        "full_name": str(repo_meta.get("full_name") or clean_id),
        "display_name": str(repo_meta.get("full_name") or clean_id),
        "repository_url": git_manifest.get("source_url") if git_manifest else None,
        "source_type": "baseline_corpus",
        "is_baseline_corpus": True,
        "indexing_status": "ready",
        "default_branch": repo_meta.get("default_branch") or git_params.get("branch"),
        "head_sha": (git_manifest or {}).get("head_sha")
        or (commits[0].commit_sha if commits else None),
        "commits_count": len(commits),
        "issues_count": (gh_params.get("issues") or {}).get("record_count"),
        "pull_requests_count": (gh_params.get("pull_requests") or {}).get("record_count"),
        "language": repo_meta.get("language"),
        "license_spdx": repo_meta.get("license_spdx"),
        "git_repo_available": paths.repo_dir.exists() and (paths.repo_dir / ".git").exists(),
        "features_indexed": paths.features_jsonl.exists(),
        "model_ready": model_ready,
        "earliest_commit_utc": earliest_utc,
        "latest_commit_utc": latest_utc,
        "extraction_timestamp_utc": (git_manifest or {}).get("generated_at_utc"),
        "last_indexed_utc": (git_manifest or {}).get("generated_at_utc"),
        "indexing_error": None,
        "feature_availability": None,
        "domain_warning": None,
        "mvp_scope_note": (
            "Primary reference corpus (read-only) used to train the baseline defect model."
        ),
    }


def _build_onboarded_repo_summary(
    paths: ResolvedRepositoryPaths, settings: Settings
) -> dict[str, Any]:
    entry = paths.registry_entry or {}
    feat_avail = entry.get("feature_availability") or _read_json_if_exists(
        resolve_safe_subpath(paths.proc_dir, "features", "feature_availability.json")
    )
    model_ready = (
        settings.artifacts_dir / "models" / "selected_model_pipeline.joblib"
    ).exists()
    indexing_status = str(entry.get("indexing_status") or "pending")
    commits_count = int(entry.get("commits_count") or 0)
    if indexing_status == "ready" and commits_count == 0 and paths.commits_jsonl.exists():
        with _INDEX_LOCK:
            commits_count = len(_load_indexed_commits(str(paths.commits_jsonl)))

    domain_warning = build_domain_warning(
        is_baseline_corpus=False, feature_availability=feat_avail
    )

    return {
        "repository_id": paths.repository_id,
        "full_name": str(entry.get("full_name") or paths.repository_id),
        "display_name": str(entry.get("display_name") or entry.get("full_name") or paths.repository_id),
        "repository_url": entry.get("repository_url"),
        "source_type": "onboarded_https",
        "is_baseline_corpus": False,
        "indexing_status": indexing_status,
        "progress_stage": str(entry.get("progress_stage") or (
            "repository_validation"
            if indexing_status == "pending"
            else "failed"
            if indexing_status == "failed"
            else "results_ready"
            if indexing_status == "ready"
            else indexing_status
        )),
        "default_branch": entry.get("default_branch"),
        "head_sha": entry.get("head_sha"),
        "commits_count": commits_count,
        "issues_count": None,
        "pull_requests_count": None,
        "language": entry.get("language"),
        "license_spdx": None,
        "git_repo_available": paths.repo_dir.exists() and (paths.repo_dir / ".git").exists(),
        "features_indexed": paths.features_jsonl.exists(),
        "model_ready": model_ready and indexing_status == "ready",
        "earliest_commit_utc": entry.get("earliest_commit_utc"),
        "latest_commit_utc": entry.get("latest_commit_utc"),
        "extraction_timestamp_utc": entry.get("last_indexed_utc"),
        "last_indexed_utc": entry.get("last_indexed_utc"),
        "indexing_error": entry.get("error_message"),
        "feature_availability": feat_avail,
        "domain_warning": domain_warning,
        "mvp_scope_note": (
            "Externally onboarded repository indexed in isolated storage. "
            "Predictions use the FastAPI-trained model experimentally."
        ),
    }


def list_indexed_repositories(settings: Settings) -> list[dict[str, Any]]:
    """Return metadata for baseline corpora and all onboarded external repositories."""
    repos: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if settings.raw_data_dir.exists():
        for entry in sorted(settings.raw_data_dir.iterdir()):
            if entry.is_dir() and (entry / "commits.jsonl").exists():
                paths = resolve_repository_paths(entry.name, settings)
                repos.append(_build_baseline_repo_summary(paths, settings))
                seen_ids.add(entry.name)

    registry = RepositoryRegistry(settings.repositories_dir)
    for reg_entry in registry.list_entries():
        rid = str(reg_entry.get("repository_id") or "").strip()
        if not rid or rid in seen_ids:
            continue
        paths = resolve_repository_paths(rid, settings)
        repos.append(_build_onboarded_repo_summary(paths, settings))
        seen_ids.add(rid)

    return repos


def get_indexed_repository(repo_id: str, settings: Settings) -> dict[str, Any]:
    paths = resolve_repository_paths(repo_id, settings)
    if paths.is_baseline_corpus:
        return _build_baseline_repo_summary(paths, settings)
    return _build_onboarded_repo_summary(paths, settings)


def list_repository_commits(
    repo_id: str,
    *,
    settings: Settings,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[dict[str, Any]]]:
    """List extracted commit metadata for a ready repository (never exposes SZZ labels)."""
    paths = resolve_repository_paths(repo_id, settings)
    if not paths.is_baseline_corpus and paths.indexing_status != "ready":
        raise AppError(
            code="repository_not_ready",
            message=(
                f"Repository '{paths.repository_id}' is currently '{paths.indexing_status}'. "
                "Commits will be available once indexing completes."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )
    if not paths.commits_jsonl.exists():
        raise AppError(
            code="repository_not_ready",
            message=f"Commit index for repository '{paths.repository_id}' is not available yet.",
            status_code=status.HTTP_409_CONFLICT,
        )

    with _INDEX_LOCK:
        commits = _load_indexed_commits(str(paths.commits_jsonl))
        indexed_shas = _load_indexed_feature_shas(str(paths.features_jsonl))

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
