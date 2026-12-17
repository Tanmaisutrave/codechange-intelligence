"""Persisted, cached repository file-level risk classification service."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import threading
from typing import Any, Literal

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import redact_sensitive_text, resolve_safe_subpath, validate_repo_id
from app.ml.dependency_extractor import (
    ExtractedDependencyRelationship,
    RepositoryDependencyExtractionResult,
)
from app.ml.file_risk_analyzer import (
    FORMULA_VERSION,
    INDICATOR_TYPE,
    analyze_repository_file_risks,
)
from app.services.dependency_graph_service import resolve_dependency_graph_path
from app.services.repository_index_service import (
    ResolvedRepositoryPaths,
    _load_indexed_commits,
    resolve_repository_paths,
)

logger = logging.getLogger("codechange.file_risk")

_RISK_LOCKS_GUARD = threading.Lock()
_RISK_LOCKS: dict[str, threading.RLock] = {}
_CACHE_LOCK = threading.RLock()

FileRiskCategory = Literal["HIGH", "MEDIUM", "LOW", "UNAVAILABLE"]

CLASSIFICATION_BOUNDARIES: dict[str, str] = {
    "HIGH": "risk_score >= 45.0 (Phase 1 Critical >= 70.0 and High 45.0–69.99)",
    "MEDIUM": "22.0 <= risk_score < 45.0",
    "LOW": "risk_score < 22.0",
    "UNAVAILABLE": "risk_score is null (insufficient signals < 0.30 weight, binary asset, or documentation file)",
}

MODEL_SCOPE_NOTE = (
    "File risk scores use Phase 1's deterministic heuristic indicator combining Git history, "
    "language-aware structural complexity, and dependency coupling. Production ML model "
    "baseline_v1_68 remains strictly commit-level and does not output file-level probabilities."
)


def _get_risk_lock(repo_id: str) -> threading.RLock:
    with _RISK_LOCKS_GUARD:
        lock = _RISK_LOCKS.get(repo_id)
        if lock is None:
            lock = threading.RLock()
            _RISK_LOCKS[repo_id] = lock
        return lock


def resolve_file_risk_path(paths: ResolvedRepositoryPaths) -> Path:
    """Resolve confined artifact path for storing a repository's file risk analysis."""
    risk_dir = resolve_safe_subpath(paths.proc_dir, "risk")
    return resolve_safe_subpath(risk_dir, "file_risks.json")


def map_score_to_category(risk_score: float | None) -> FileRiskCategory:
    """Map Phase 1 deterministic 0–100 score onto HIGH / MEDIUM / LOW / UNAVAILABLE."""
    if risk_score is None:
        return "UNAVAILABLE"
    if risk_score >= 45.0:
        return "HIGH"
    if risk_score >= 22.0:
        return "MEDIUM"
    return "LOW"


def _atomic_write_json(target_path: Path, payload: dict[str, Any]) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp_path, target_path)


@lru_cache(maxsize=16)
def _load_persisted_risk_cached(
    risk_path_str: str,
    mtime_ns: int,
    size_bytes: int,
) -> dict[str, Any]:
    _ = (mtime_ns, size_bytes)
    payload = json.loads(Path(risk_path_str).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Persisted file risk JSON is not an object.")
    return payload


def clear_file_risk_caches() -> None:
    """Clear in-memory persisted file risk analysis LRU cache."""
    with _CACHE_LOCK:
        _load_persisted_risk_cached.cache_clear()


def invalidate_repository_file_risks(repo_id: str, settings: Settings) -> None:
    """Remove stale persisted file risk state when indexing/re-indexing begins."""
    try:
        paths = resolve_repository_paths(repo_id, settings)
    except AppError:
        return
    risk_path = resolve_file_risk_path(paths)
    lock = _get_risk_lock(paths.repository_id)
    with lock:
        try:
            risk_path.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning(
                "Could not clear previous file risk analysis for '%s': %s",
                paths.repository_id,
                type(exc).__name__,
            )
        clear_file_risk_caches()


def _expected_head_sha(paths: ResolvedRepositoryPaths, settings: Settings) -> str | None:
    if not paths.is_baseline_corpus:
        entry = paths.registry_entry or {}
        sha = entry.get("head_sha")
        return str(sha) if sha else None

    git_manifest_path = resolve_safe_subpath(
        settings.manifests_dir, f"{paths.repository_id}_git_extract.json"
    )
    if git_manifest_path.exists():
        try:
            manifest = json.loads(git_manifest_path.read_text(encoding="utf-8"))
            sha = manifest.get("head_sha")
            if sha:
                return str(sha)
        except (OSError, ValueError):
            pass
    return None


def _try_reuse_dependency_extraction(
    paths: ResolvedRepositoryPaths,
    *,
    expected_sha: str | None,
) -> RepositoryDependencyExtractionResult | None:
    """Reuse persisted Phase 2 dependency graph output to avoid duplicate AST scans."""
    graph_path = resolve_dependency_graph_path(paths)
    if not graph_path.exists():
        return None
    try:
        graph_data = json.loads(graph_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(graph_data, dict):
        return None
    if expected_sha is not None and graph_data.get("head_sha") != expected_sha:
        return None
    if graph_data.get("graph_status") != "ready":
        return None

    node_lang_map: dict[str, str] = {}
    for node in graph_data.get("nodes") or []:
        nid = str(node.get("id") or "")
        if nid:
            node_lang_map[nid] = str(node.get("language") or "Unknown")

    relationships: list[ExtractedDependencyRelationship] = []
    for edge in graph_data.get("edges") or []:
        src_id = str(edge.get("source") or "")
        tgt_id = str(edge.get("target") or "")
        if not src_id.startswith("file:"):
            continue
        src_file = src_id[5:]
        res_status = str(edge.get("resolution_status") or "unresolved")
        if res_status not in {"internal", "external", "unresolved"}:
            continue
        if res_status == "internal" and tgt_id.startswith("file:"):
            target_val = tgt_id[5:]
        else:
            target_val = str(edge.get("raw_specifier") or tgt_id)
        relationships.append(
            ExtractedDependencyRelationship(
                source_file=src_file,
                target=target_val,
                raw_specifier=str(edge.get("raw_specifier") or target_val),
                dependency_type=str(edge.get("dependency_type") or "import"),  # type: ignore[arg-type]
                language=node_lang_map.get(src_id, "Unknown"),
                resolution_status=res_status,  # type: ignore[arg-type]
            )
        )

    return RepositoryDependencyExtractionResult(
        files_scanned=int(graph_data.get("files_scanned") or 0),
        files_parsed=int(graph_data.get("files_parsed") or 0),
        files_failed=int(graph_data.get("files_failed") or 0),
        language_counts=dict(graph_data.get("language_counts") or {}),
        relationships=relationships,
        circular_dependencies=[
            list(cyc) for cyc in (graph_data.get("circular_dependencies") or [])
        ],
    )


def _build_status_only_payload(
    *,
    repository_id: str,
    head_sha: str | None,
    analysis_status: Literal["empty", "unavailable", "failed"],
    message: str,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "formula_version": FORMULA_VERSION,
        "indicator_type": INDICATOR_TYPE,
        "repository_id": repository_id,
        "head_sha": head_sha,
        "analysis_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_status": analysis_status,
        "message": message,
        "model_scope_note": MODEL_SCOPE_NOTE,
        "classification_boundaries": dict(CLASSIFICATION_BOUNDARIES),
        "total_files": 0,
        "high_risk_count": 0,
        "medium_risk_count": 0,
        "low_risk_count": 0,
        "unavailable_count": 0,
        "language_counts": {},
        "files": [],
    }


def _build_payload_from_analysis(
    *,
    repository_id: str,
    head_sha: str | None,
    analysis_files: list[dict[str, Any]],
    language_counts: dict[str, int],
    has_working_tree: bool,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    high_count = 0
    med_count = 0
    low_count = 0
    unavail_count = 0

    enriched_files: list[dict[str, Any]] = []
    for item in analysis_files:
        category = map_score_to_category(item.get("risk_score"))
        if category == "HIGH":
            high_count += 1
        elif category == "MEDIUM":
            med_count += 1
        elif category == "LOW":
            low_count += 1
        else:
            unavail_count += 1
        enriched_files.append(
            {
                **item,
                "risk_category": category,
            }
        )

    total = len(enriched_files)
    if total == 0:
        status_val: Literal["ready", "empty", "unavailable", "failed"] = "empty"
        message = "Repository contains no indexed files for file-level risk analysis."
    else:
        status_val = "ready"
        message = (
            None
            if has_working_tree
            else "Analyzed strictly from indexed commit history; working tree unavailable for AST and dependency metrics."
        )

    return {
        "schema_version": "1.0",
        "formula_version": FORMULA_VERSION,
        "indicator_type": INDICATOR_TYPE,
        "repository_id": repository_id,
        "head_sha": head_sha,
        "analysis_timestamp_utc": now_iso,
        "analysis_status": status_val,
        "message": message,
        "model_scope_note": MODEL_SCOPE_NOTE,
        "classification_boundaries": dict(CLASSIFICATION_BOUNDARIES),
        "total_files": total,
        "high_risk_count": high_count,
        "medium_risk_count": med_count,
        "low_risk_count": low_count,
        "unavailable_count": unavail_count,
        "language_counts": dict(language_counts),
        "files": enriched_files,
    }


def refresh_repository_file_risks(
    paths: ResolvedRepositoryPaths,
    settings: Settings,
    *,
    head_sha: str | None = None,
) -> dict[str, Any]:
    """Compute and atomically persist fresh Phase 1 file-level risk assessments."""
    _ = settings
    risk_path = resolve_file_risk_path(paths)
    lock = _get_risk_lock(paths.repository_id)

    with lock:
        has_commits = paths.commits_jsonl.exists()
        has_repo_dir = paths.repo_dir.exists() and paths.repo_dir.is_dir()

        if not has_commits and not has_repo_dir:
            payload = _build_status_only_payload(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                analysis_status="unavailable",
                message=(
                    f"Neither commit index nor source working tree is available for '{paths.repository_id}'."
                ),
            )
            _atomic_write_json(risk_path, payload)
            clear_file_risk_caches()
            return payload

        try:
            commits = (
                _load_indexed_commits(str(paths.commits_jsonl))
                if has_commits
                else []
            )
            reused_deps = (
                _try_reuse_dependency_extraction(paths, expected_sha=head_sha)
                if has_repo_dir
                else None
            )
            analysis = analyze_repository_file_risks(
                commits,
                repository_id=paths.repository_id,
                repo_dir=paths.repo_dir if has_repo_dir else None,
                dependency_extraction=reused_deps,
            )
            serialized = analysis.to_dict()
            payload = _build_payload_from_analysis(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                analysis_files=serialized["files"],
                language_counts=serialized["language_counts"],
                has_working_tree=has_repo_dir,
            )
        except Exception as exc:
            safe_err = redact_sensitive_text(str(exc)) or type(exc).__name__
            logger.warning(
                "File risk analysis failed safely for '%s': %s",
                paths.repository_id,
                safe_err,
            )
            payload = _build_status_only_payload(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                analysis_status="failed",
                message=f"File risk analysis failed safely: {safe_err[:300]}",
            )

        _atomic_write_json(risk_path, payload)
        clear_file_risk_caches()
        return payload


def _sort_files(
    files: list[dict[str, Any]],
    *,
    sort_by: Literal["risk_score", "churn", "commit_count", "cyclomatic_complexity", "file_path"],
    sort_order: Literal["asc", "desc"],
) -> list[dict[str, Any]]:
    reverse = sort_order == "desc"

    def _sort_key(item: dict[str, Any]) -> tuple[Any, ...]:
        metrics = item.get("metrics") or {}
        path_val = str(item.get("file_path") or "")

        if sort_by == "file_path":
            return (path_val,)

        if sort_by == "risk_score":
            raw = item.get("risk_score")
        elif sort_by == "churn":
            raw = metrics.get("total_churn")
        elif sort_by == "commit_count":
            raw = metrics.get("commit_count")
        else:  # cyclomatic_complexity
            raw = metrics.get("cyclomatic_complexity")

        if raw is None:
            # Always place unavailable/null metric rows cleanly after scored items
            return (1, 0.0, path_val)

        num = float(raw)
        return (0, -num if reverse else num, path_val)

    return sorted(files, key=_sort_key, reverse=(sort_by == "file_path" and reverse))


def _filter_and_paginate(
    payload: dict[str, Any],
    *,
    risk_category: FileRiskCategory | None,
    search: str | None,
    language: str | None,
    sort_by: Literal["risk_score", "churn", "commit_count", "cyclomatic_complexity", "file_path"],
    sort_order: Literal["asc", "desc"],
    limit: int,
    offset: int,
) -> dict[str, Any]:
    all_files: list[dict[str, Any]] = list(payload.get("files") or [])

    clean_search = (search or "").strip().lower()
    clean_lang = (language or "").strip().lower()

    filtered: list[dict[str, Any]] = []
    for item in all_files:
        if risk_category is not None and item.get("risk_category") != risk_category:
            continue
        if clean_lang and str(item.get("language") or "").strip().lower() != clean_lang:
            continue
        if clean_search:
            fpath = str(item.get("file_path") or "").lower()
            fname = str(item.get("file_name") or "").lower()
            if clean_search not in fpath and clean_search not in fname:
                continue
        filtered.append(item)

    ordered = _sort_files(filtered, sort_by=sort_by, sort_order=sort_order)
    filtered_count = len(ordered)
    page_items = ordered[offset : offset + limit]
    returned_count = len(page_items)
    has_more = (offset + returned_count) < filtered_count
    truncated = filtered_count > returned_count

    return {
        **payload,
        "filtered_count": filtered_count,
        "returned_count": returned_count,
        "limit": limit,
        "offset": offset,
        "has_more": has_more,
        "truncated": truncated,
        "files": page_items,
    }


def get_repository_file_risks(
    repo_id: str,
    *,
    settings: Settings,
    risk_category: FileRiskCategory | None = None,
    search: str | None = None,
    language: str | None = None,
    sort_by: Literal[
        "risk_score", "churn", "commit_count", "cyclomatic_complexity", "file_path"
    ] = "risk_score",
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Retrieve persisted (or lazily computed) classified file-level risk analysis."""
    clean_id = validate_repo_id(repo_id)
    paths = resolve_repository_paths(clean_id, settings)

    if not paths.is_baseline_corpus and paths.indexing_status != "ready":
        raise AppError(
            code="repository_not_ready",
            message=(
                f"Repository '{paths.repository_id}' is currently '{paths.indexing_status}'. "
                "File risk analysis will be available once indexing completes."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    expected_sha = _expected_head_sha(paths, settings)
    risk_path = resolve_file_risk_path(paths)
    lock = _get_risk_lock(paths.repository_id)

    payload: dict[str, Any] | None = None
    with lock:
        if risk_path.exists():
            try:
                stat_res = risk_path.stat()
                with _CACHE_LOCK:
                    cached = _load_persisted_risk_cached(
                        str(risk_path),
                        int(stat_res.st_mtime_ns),
                        int(stat_res.st_size),
                    )
                cached_sha = cached.get("head_sha")
                cached_formula = cached.get("formula_version")
                # Never expose stale data from an older commit SHA or older formula version
                if cached_formula == FORMULA_VERSION and (
                    expected_sha is None or cached_sha == expected_sha
                ):
                    payload = cached
            except (OSError, ValueError) as exc:
                logger.warning(
                    "Invalid persisted file risk JSON for '%s'; rebuilding: %s",
                    paths.repository_id,
                    type(exc).__name__,
                )
                payload = None

        if payload is None:
            payload = refresh_repository_file_risks(
                paths,
                settings,
                head_sha=expected_sha,
            )

    return _filter_and_paginate(
        payload,
        risk_category=risk_category,
        search=search,
        language=language,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
