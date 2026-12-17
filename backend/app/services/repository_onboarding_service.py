"""Secure background onboarding, cloning, and feature-indexing service for Git repositories."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
import threading
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    redact_sensitive_text,
    resolve_safe_subpath,
    validate_git_ref_or_range,
    validate_repo_id,
    validate_supported_git_hosting_url,
)
from app.services.dependency_graph_service import (
    clear_dependency_graph_caches,
    invalidate_repository_dependency_graph,
    refresh_repository_dependency_graph,
)
from app.services.explanation_service import clear_explanation_caches
from app.services.file_risk_service import (
    clear_file_risk_caches,
    invalidate_repository_file_risks,
    refresh_repository_file_risks,
)
from app.services.prediction_service import _load_indexed_features_map
from app.services.repository_index_service import (
    ResolvedRepositoryPaths,
    build_domain_warning,
    clear_repository_index_caches,
    get_indexed_repository,
    list_indexed_repositories,
    resolve_repository_paths,
)
from ml.datasets.data_validator import validate_commits_jsonl
from ml.datasets.git_extractor import (
    GitExtractionError,
    extract_commits,
    get_default_branch,
    get_repository_head_sha,
    save_commits_jsonl,
    update_or_clone_repository_safely,
)
from ml.datasets.provenance import write_provenance_manifest
from ml.features.feature_builder import get_schema_for_groups
from ml.features.inference_builder import build_inference_feature_dataset
from storage.repository_registry import ACTIVE_JOBS, REGISTRY_LOCK, RepositoryRegistry

logger = logging.getLogger("codechange.onboarding")

_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="repo-indexer")
_JOB_FUTURES: dict[str, Future[None]] = {}
_REPO_LOCKS_GUARD = threading.Lock()
_REPO_LOCKS: dict[str, threading.RLock] = {}


def _get_repo_lock(repo_id: str) -> threading.RLock:
    with _REPO_LOCKS_GUARD:
        lock = _REPO_LOCKS.get(repo_id)
        if lock is None:
            lock = threading.RLock()
            _REPO_LOCKS[repo_id] = lock
        return lock


def _load_expected_feature_columns(settings: Settings) -> list[str]:
    cols_path = settings.artifacts_dir / "models" / "feature_columns.json"
    if cols_path.exists():
        doc = json.loads(cols_path.read_text(encoding="utf-8"))
        cols = doc.get("feature_columns")
        if isinstance(cols, list) and cols:
            return [str(c) for c in cols]
    return [item["name"] for item in get_schema_for_groups()]


def _resolve_onboarding_source(
    *,
    repository_url: str,
    settings: Settings,
) -> tuple[str, str, str]:
    """Validate repository URL strictly against allowed HTTPS hosts (or opt-in local test path)."""
    raw = (repository_url or "").strip()
    if not raw:
        raise AppError(
            code="invalid_repository_url",
            message="Repository URL must not be empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if (
        settings.allow_local_test_repos
        and "://" not in raw
        and "@" not in raw
        and not raw.startswith("-")
    ):
        local_path = Path(raw)
        if local_path.exists() and local_path.is_dir():
            slug_base = re.sub(r"[^a-z0-9._-]+", "-", local_path.name.lower()).strip(".-_") or "repo"
            repo_id = validate_repo_id(f"local-{slug_base}"[:64])
            return str(local_path.resolve()), f"local/{local_path.name}", repo_id

    canonical_url, full_name, repo_id, _host = validate_supported_git_hosting_url(
        raw,
        allowed_hosts=settings.allowed_git_hosts,
    )
    return canonical_url, full_name, repo_id


def _assert_not_duplicate(
    *,
    repo_id: str,
    full_name: str,
    canonical_url: str,
    settings: Settings,
) -> None:
    baseline_repos = [
        r for r in list_indexed_repositories(settings) if r.get("is_baseline_corpus")
    ]
    norm_full = full_name.strip().lower()
    for base in baseline_repos:
        if (
            str(base.get("repository_id") or "").lower() == repo_id.lower()
            or str(base.get("full_name") or "").lower() == norm_full
            or str(base.get("repository_url") or "").lower().rstrip(".git")
            == canonical_url.lower().rstrip(".git")
        ):
            raise AppError(
                code="duplicate_repository",
                message=f"Repository '{full_name}' is already indexed as the baseline corpus.",
                status_code=status.HTTP_409_CONFLICT,
            )

    registry = RepositoryRegistry(settings.repositories_dir)
    dup = registry.find_duplicate(
        repo_id=repo_id, full_name=full_name, canonical_url=canonical_url
    )
    if dup is not None:
        raise AppError(
            code="duplicate_repository",
            message=(
                f"Repository '{full_name}' is already registered under id "
                f"'{dup.get('repository_id')}' (status: {dup.get('indexing_status')})."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )


def _run_clone_and_index_pipeline(repo_id: str, settings: Settings) -> None:
    repo_lock = _get_repo_lock(repo_id)
    with repo_lock:
        _run_clone_and_index_pipeline_locked(repo_id, settings)


def _run_clone_and_index_pipeline_locked(repo_id: str, settings: Settings) -> None:
    registry = RepositoryRegistry(settings.repositories_dir)
    entry = registry.get_entry(repo_id)
    if entry is None:
        return

    repo_root = resolve_safe_subpath(settings.repositories_dir, repo_id)
    repo_dir = resolve_safe_subpath(repo_root, "repo")
    commits_jsonl = resolve_safe_subpath(repo_root, "commits.jsonl")
    features_dir = resolve_safe_subpath(repo_root, "features")
    features_jsonl = resolve_safe_subpath(features_dir, "commit_features.jsonl")
    schema_json = resolve_safe_subpath(features_dir, "feature_schema.json")
    avail_json = resolve_safe_subpath(features_dir, "feature_availability.json")
    manifests_dir = resolve_safe_subpath(repo_root, "manifests")
    git_manifest_path = resolve_safe_subpath(manifests_dir, "git_extract.json")
    feat_manifest_path = resolve_safe_subpath(manifests_dir, "feature_build.json")

    try:
        invalidate_repository_dependency_graph(repo_id, settings)
        invalidate_repository_file_risks(repo_id, settings)
        registry.upsert_entry(
            repo_id,
            {
                "indexing_status": "cloning",
                "progress_stage": "repository_cloning",
                "error_message": None,
            },
        )
        update_or_clone_repository_safely(
            str(entry["repository_url"]),
            repo_dir,
            depth=settings.clone_depth,
            branch=entry.get("requested_branch"),
            timeout_seconds=settings.git_clone_timeout_seconds,
            allow_local_path=settings.allow_local_test_repos,
            allowed_parent=repo_root,
        )

        registry.upsert_entry(
            repo_id,
            {
                "indexing_status": "indexing",
                "progress_stage": "commit_extraction",
            },
        )
        detected_branch = entry.get("requested_branch") or get_default_branch(repo_dir)
        head_sha = get_repository_head_sha(repo_dir)
        commits = extract_commits(
            repo_dir,
            repository_id=repo_id,
            max_commits=settings.max_indexed_commits,
        )
        if not commits:
            raise GitExtractionError(
                f"Cloned repository '{entry.get('full_name')}' contains zero readable commits."
            )

        save_commits_jsonl(commits, commits_jsonl)
        write_provenance_manifest(
            git_manifest_path,
            stage="multi_repo_git_extraction",
            source_url=str(entry.get("repository_url")),
            repository=str(entry.get("full_name")),
            head_sha=head_sha,
            parameters={
                "repository_id": repo_id,
                "branch": detected_branch,
                "clone_depth": settings.clone_depth,
                "max_indexed_commits": settings.max_indexed_commits,
                "commit_count": len(commits),
            },
            artifacts=[commits_jsonl],
        )

        dq_report = validate_commits_jsonl(
            commits_jsonl,
            repo_dir=repo_dir if len(commits) < settings.max_indexed_commits else None,
            manifest_path=git_manifest_path,
        )
        if not dq_report.passed:
            raise AppError(
                code="commit_validation_failed",
                message=f"Extracted commit validation failed with {dq_report.error_count} error(s).",
                status_code=422,
            )

        registry.upsert_entry(
            repo_id,
            {
                "indexing_status": "indexing",
                "progress_stage": "change_feature_extraction",
            },
        )

        expected_cols = _load_expected_feature_columns(settings)
        feature_records, feat_avail = build_inference_feature_dataset(
            commits=commits,
            repo_dir=repo_dir,
            expected_feature_columns=expected_cols,
            repository_id=repo_id,
        )

        features_dir.mkdir(parents=True, exist_ok=True)
        with features_jsonl.open("w", encoding="utf-8", newline="\n") as fh:
            for rec in feature_records:
                fh.write(json.dumps(rec) + "\n")

        schema_json.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "feature_count": len(expected_cols),
                    "features": get_schema_for_groups(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        avail_json.write_text(json.dumps(feat_avail, indent=2), encoding="utf-8")

        write_provenance_manifest(
            feat_manifest_path,
            stage="multi_repo_inference_feature_build",
            source_url=str(entry.get("repository_url")),
            repository=str(entry.get("full_name")),
            head_sha=head_sha,
            parameters={
                "repository_id": repo_id,
                "feature_count": len(expected_cols),
                "commits_indexed": len(feature_records),
                "feature_availability": feat_avail,
            },
            artifacts=[features_jsonl, schema_json, avail_json],
        )

        # Build / refresh file-to-file dependency graph safely without failing indexing status.
        graph_paths = ResolvedRepositoryPaths(
            repository_id=repo_id,
            source_type=str(entry.get("source_type") or "onboarded_https"),
            is_baseline_corpus=False,
            indexing_status="indexing",
            repo_root=repo_root,
            repo_dir=repo_dir,
            commits_jsonl=commits_jsonl,
            features_jsonl=features_jsonl,
            proc_dir=repo_root,
            manifests_dir=manifests_dir,
            registry_entry=entry,
        )
        refresh_repository_dependency_graph(graph_paths, settings, head_sha=head_sha)
        refresh_repository_file_risks(graph_paths, settings, head_sha=head_sha)

        primary_lang = (
            "Python"
            if feat_avail.get("python_ast_supported_commits", 0) > 0
            else "Non-Python / Polyglot"
        )
        completed_at = datetime.now(timezone.utc).isoformat()
        registry.upsert_entry(
            repo_id,
            {
                "indexing_status": "ready",
                "progress_stage": "results_ready",
                "default_branch": detected_branch,
                "head_sha": head_sha,
                "commits_count": len(commits),
                "language": primary_lang,
                "earliest_commit_utc": dq_report.earliest_author_date_utc
                or commits[-1].author_timestamp_iso,
                "latest_commit_utc": dq_report.latest_author_date_utc
                or commits[0].author_timestamp_iso,
                "last_indexed_utc": completed_at,
                "error_message": None,
                "feature_availability": feat_avail,
            },
        )
        clear_repository_index_caches()
        clear_explanation_caches()
        clear_dependency_graph_caches()
        clear_file_risk_caches()
        _load_indexed_features_map.cache_clear()
        logger.info(
            "Repository '%s' onboarded cleanly (%d commits indexed).",
            repo_id,
            len(commits),
        )
    except Exception as exc:
        safe_msg = redact_sensitive_text(str(exc)) or type(exc).__name__
        logger.warning("Onboarding failed for '%s': %s", repo_id, safe_msg)
        registry.upsert_entry(
            repo_id,
            {
                "indexing_status": "failed",
                "progress_stage": "failed",
                "error_message": safe_msg[:500],
            },
        )
    finally:
        with REGISTRY_LOCK:
            ACTIVE_JOBS.discard(repo_id)


def _submit_background_job(repo_id: str, settings: Settings) -> Future[None]:
    with REGISTRY_LOCK:
        if repo_id in ACTIVE_JOBS:
            raise AppError(
                code="indexing_in_progress",
                message=f"Indexing is already running for repository '{repo_id}'.",
                status_code=status.HTTP_409_CONFLICT,
            )
        ACTIVE_JOBS.add(repo_id)
        fut = _EXECUTOR.submit(_run_clone_and_index_pipeline, repo_id, settings)
        _JOB_FUTURES[repo_id] = fut
        return fut


def wait_for_onboarding_job(repo_id: str, *, timeout: float = 60.0) -> None:
    """Wait for an active onboarding job to finish (primarily for deterministic tests)."""
    with REGISTRY_LOCK:
        fut = _JOB_FUTURES.get(repo_id)
    if fut is not None:
        fut.result(timeout=timeout)


def get_repository_status(repo_id: str, settings: Settings) -> dict[str, Any]:
    """Return indexing state-machine status for baseline or onboarded repositories."""
    summary = get_indexed_repository(repo_id, settings)
    paths = resolve_repository_paths(repo_id, settings)
    entry = paths.registry_entry or {}
    idx_status = str(summary["indexing_status"])
    stage_map = {
        "pending": "repository_validation",
        "cloning": "repository_cloning",
        "indexing": "change_feature_extraction",
        "ready": "results_ready",
        "failed": str(entry.get("progress_stage") or "failed"),
    }
    return {
        "repository_id": summary["repository_id"],
        "full_name": summary["full_name"],
        "repository_url": summary.get("repository_url"),
        "source_type": summary["source_type"],
        "indexing_status": idx_status,
        "progress_stage": stage_map.get(idx_status, idx_status),
        "default_branch": summary.get("default_branch"),
        "head_sha": summary.get("head_sha"),
        "commits_count": summary.get("commits_count", 0),
        "features_indexed": summary.get("features_indexed", False),
        "model_ready": summary.get("model_ready", False),
        "last_indexed_utc": summary.get("last_indexed_utc"),
        "error_message": summary.get("indexing_error"),
        "feature_availability": summary.get("feature_availability"),
        "domain_warning": build_domain_warning(
            is_baseline_corpus=paths.is_baseline_corpus,
            feature_availability=summary.get("feature_availability"),
        ),
    }


def onboard_repository(
    *,
    repository_url: str,
    settings: Settings,
    display_name: str | None = None,
    default_branch: str | None = None,
    run_async: bool = True,
) -> dict[str, Any]:
    """Register a new external Git repository and start secure clone & indexing."""
    canonical_url, full_name, repo_id = _resolve_onboarding_source(
        repository_url=repository_url, settings=settings
    )
    if repo_id == "fastapi":
        raise AppError(
            code="duplicate_repository",
            message="Identifier 'fastapi' is reserved for the baseline corpus.",
            status_code=status.HTTP_409_CONFLICT,
        )

    clean_branch: str | None = None
    if default_branch is not None:
        try:
            clean_branch = validate_git_ref_or_range(default_branch)
        except ValueError as exc:
            raise AppError(
                code="invalid_branch_name",
                message=str(exc),
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

    clean_display = (display_name or "").strip()[:120] or full_name

    _assert_not_duplicate(
        repo_id=repo_id,
        full_name=full_name,
        canonical_url=canonical_url,
        settings=settings,
    )

    registry = RepositoryRegistry(settings.repositories_dir)
    registry.upsert_entry(
        repo_id,
        {
            "full_name": full_name,
            "display_name": clean_display,
            "repository_url": canonical_url,
            "requested_branch": clean_branch,
            "default_branch": clean_branch,
            "source_type": "onboarded_https",
            "indexing_status": "pending",
            "progress_stage": "repository_validation",
            "commits_count": 0,
            "error_message": None,
        },
    )

    if run_async:
        _submit_background_job(repo_id, settings)
    else:
        with REGISTRY_LOCK:
            if repo_id in ACTIVE_JOBS:
                raise AppError(
                    code="indexing_in_progress",
                    message=f"Indexing is already running for repository '{repo_id}'.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            ACTIVE_JOBS.add(repo_id)
        _run_clone_and_index_pipeline(repo_id, settings)

    return {
        "repository": get_indexed_repository(repo_id, settings),
        "status": get_repository_status(repo_id, settings),
        "message": (
            f"Repository '{full_name}' accepted and queued for secure cloning and indexing."
        ),
    }


def trigger_reindex_repository(
    repo_id: str, settings: Settings, *, run_async: bool = True
) -> dict[str, Any]:
    """Trigger background re-indexing for an onboarded repository (blocks baseline corpus)."""
    paths = resolve_repository_paths(repo_id, settings)
    if paths.is_baseline_corpus:
        raise AppError(
            code="baseline_repository_readonly",
            message="The primary FastAPI baseline corpus is read-only and cannot be re-cloned or modified.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    registry = RepositoryRegistry(settings.repositories_dir)
    with REGISTRY_LOCK:
        if paths.repository_id in ACTIVE_JOBS:
            raise AppError(
                code="indexing_in_progress",
                message=f"Indexing is already running for repository '{paths.repository_id}'.",
                status_code=status.HTTP_409_CONFLICT,
            )
        registry.upsert_entry(
            paths.repository_id,
            {
                "indexing_status": "pending",
                "progress_stage": "repository_validation",
                "error_message": None,
            },
        )
        if not run_async:
            ACTIVE_JOBS.add(paths.repository_id)

    if run_async:
        _submit_background_job(paths.repository_id, settings)
    else:
        _run_clone_and_index_pipeline(paths.repository_id, settings)

    return get_repository_status(paths.repository_id, settings)
