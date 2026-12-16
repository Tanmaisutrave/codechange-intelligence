"""Repository dependency graph persistence, caching, lifecycle refresh, and bounded retrieval."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import logging
import os
from pathlib import Path, PurePosixPath
import threading
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import redact_sensitive_text, resolve_safe_subpath, validate_repo_id
from app.ml.dependency_extractor import (
    ExtractedDependencyRelationship,
    RepositoryDependencyExtractionResult,
    extract_repository_dependencies,
)
from app.ml.language_detection import detect_file_language
from app.services.repository_index_service import (
    ResolvedRepositoryPaths,
    resolve_repository_paths,
)

logger = logging.getLogger("codechange.dependency_graph")

_GRAPH_LOCKS_GUARD = threading.Lock()
_GRAPH_LOCKS: dict[str, threading.RLock] = {}
_CACHE_LOCK = threading.RLock()
_EXTRACTOR_VERSION = "1.1"


def _get_graph_lock(repo_id: str) -> threading.RLock:
    with _GRAPH_LOCKS_GUARD:
        lock = _GRAPH_LOCKS.get(repo_id)
        if lock is None:
            lock = threading.RLock()
            _GRAPH_LOCKS[repo_id] = lock
        return lock


def resolve_dependency_graph_path(paths: ResolvedRepositoryPaths) -> Path:
    """Resolve confined artifact path for storing a repository's dependency graph."""
    deps_dir = resolve_safe_subpath(paths.proc_dir, "dependencies")
    return resolve_safe_subpath(deps_dir, "dependency_graph.json")


def _classify_internal_file_type(rel_posix: str, category: str) -> str:
    lower = rel_posix.lower()
    name = PurePosixPath(lower).name
    if (
        "/tests/" in f"/{lower}"
        or "/test/" in f"/{lower}"
        or "/__tests__/" in f"/{lower}"
        or name.startswith("test_")
        or name.endswith(("_test.go", ".spec.ts", ".spec.tsx", ".spec.js", ".spec.jsx"))
        or name.endswith((".test.ts", ".test.tsx", ".test.js", ".test.jsx"))
    ):
        return "test"
    if category == "data_config" or lower.endswith((".json", ".yaml", ".yml", ".toml", ".ini")):
        return "config"
    return "source"


def _make_node_id(rel: ExtractedDependencyRelationship, *, is_source: bool) -> str:
    if is_source or rel.resolution_status == "internal":
        path_val = rel.source_file if is_source else rel.target
        return f"file:{path_val}"
    lang_slug = rel.language.strip().lower()
    if rel.resolution_status == "external":
        return f"ext:{lang_slug}:{rel.target}"
    return f"unresolved:{lang_slug}:{rel.target}"


def _make_edge_id(source_id: str, target_id: str, resolution_status: str) -> str:
    digest = hashlib.sha1(
        f"{source_id}->{target_id}:{resolution_status}".encode("utf-8")
    ).hexdigest()[:16]
    return f"edge:{digest}"


def build_graph_payload_from_extraction(
    *,
    repository_id: str,
    head_sha: str | None,
    extraction: RepositoryDependencyExtractionResult,
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    """Transform deduplicated Phase 1 relationships into canonical graph nodes & edges."""
    timestamp = generated_at_utc or datetime.now(timezone.utc).isoformat()
    incoming_counts: dict[str, int] = defaultdict(int)
    outgoing_counts: dict[str, int] = defaultdict(int)

    node_specs: dict[str, dict[str, Any]] = {}
    edge_map: dict[tuple[str, str, str], dict[str, Any]] = {}

    for rel in extraction.relationships:
        src_id = _make_node_id(rel, is_source=True)
        tgt_id = _make_node_id(rel, is_source=False)

        if src_id not in node_specs:
            src_lang, src_cat, _ = detect_file_language(rel.source_file)
            node_specs[src_id] = {
                "id": src_id,
                "node_kind": "internal_file",
                "file_path": rel.source_file,
                "file_name": PurePosixPath(rel.source_file).name or rel.source_file,
                "language": rel.language or src_lang,
                "file_type": _classify_internal_file_type(rel.source_file, src_cat),
            }

        if tgt_id not in node_specs:
            if rel.resolution_status == "internal":
                tgt_lang, tgt_cat, _ = detect_file_language(rel.target)
                node_specs[tgt_id] = {
                    "id": tgt_id,
                    "node_kind": "internal_file",
                    "file_path": rel.target,
                    "file_name": PurePosixPath(rel.target).name or rel.target,
                    "language": tgt_lang if tgt_lang != "Unknown" else rel.language,
                    "file_type": _classify_internal_file_type(rel.target, tgt_cat),
                }
            elif rel.resolution_status == "external":
                node_specs[tgt_id] = {
                    "id": tgt_id,
                    "node_kind": "external_package",
                    "file_path": rel.target,
                    "file_name": rel.target,
                    "language": rel.language,
                    "file_type": "external_package",
                }
            else:
                node_specs[tgt_id] = {
                    "id": tgt_id,
                    "node_kind": "unresolved_target",
                    "file_path": rel.target,
                    "file_name": PurePosixPath(rel.target).name or rel.target,
                    "language": rel.language,
                    "file_type": "unresolved",
                }

        edge_key = (src_id, tgt_id, rel.resolution_status)
        if edge_key not in edge_map:
            outgoing_counts[src_id] += 1
            incoming_counts[tgt_id] += 1
            edge_map[edge_key] = {
                "id": _make_edge_id(src_id, tgt_id, rel.resolution_status),
                "source": src_id,
                "target": tgt_id,
                "dependency_type": rel.dependency_type,
                "resolution_status": rel.resolution_status,
                "raw_specifier": rel.raw_specifier,
            }

    nodes: list[dict[str, Any]] = []
    for nid, spec in node_specs.items():
        inc = incoming_counts.get(nid, 0)
        out = outgoing_counts.get(nid, 0)
        nodes.append(
            {
                **spec,
                "incoming_count": inc,
                "outgoing_count": out,
                "dependency_count": inc + out,
            }
        )

    # Sort deterministically: internal files first by highest degree, then ID.
    kind_order = {"internal_file": 0, "external_package": 1, "unresolved_target": 2}
    nodes.sort(
        key=lambda n: (
            kind_order.get(n["node_kind"], 3),
            -int(n["dependency_count"]),
            n["id"],
        )
    )
    edges = sorted(
        edge_map.values(),
        key=lambda e: (e["resolution_status"], e["source"], e["target"], e["id"]),
    )

    internal_nodes_count = sum(1 for n in nodes if n["node_kind"] == "internal_file")
    external_nodes_count = sum(1 for n in nodes if n["node_kind"] == "external_package")
    unresolved_nodes_count = sum(1 for n in nodes if n["node_kind"] == "unresolved_target")
    internal_edges_count = sum(1 for e in edges if e["resolution_status"] == "internal")
    external_edges_count = sum(1 for e in edges if e["resolution_status"] == "external")
    unresolved_edges_count = sum(1 for e in edges if e["resolution_status"] == "unresolved")

    if not edges:
        graph_status = "empty"
        message = (
            f"No import dependencies detected across {extraction.files_scanned} scanned source file(s)."
            if extraction.files_scanned > 0
            else "Repository contains no supported source files for dependency extraction."
        )
    else:
        graph_status = "ready"
        message = None

    return {
        "schema_version": "1.0",
        "extractor_version": _EXTRACTOR_VERSION,
        "repository_id": repository_id,
        "head_sha": head_sha,
        "generated_at_utc": timestamp,
        "graph_status": graph_status,
        "message": message,
        "files_scanned": extraction.files_scanned,
        "files_parsed": extraction.files_parsed,
        "files_failed": extraction.files_failed,
        "internal_nodes_count": internal_nodes_count,
        "external_nodes_count": external_nodes_count,
        "unresolved_nodes_count": unresolved_nodes_count,
        "total_nodes_count": len(nodes),
        "total_edges_count": len(edges),
        "internal_edges_count": internal_edges_count,
        "external_edges_count": external_edges_count,
        "unresolved_edges_count": unresolved_edges_count,
        "truncated": False,
        "language_counts": dict(extraction.language_counts),
        "circular_dependencies": [list(c) for c in extraction.circular_dependencies],
        "nodes": nodes,
        "edges": edges,
    }


def _build_status_only_payload(
    *,
    repository_id: str,
    head_sha: str | None,
    graph_status: str,
    message: str,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "extractor_version": _EXTRACTOR_VERSION,
        "repository_id": repository_id,
        "head_sha": head_sha,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "graph_status": graph_status,
        "message": message,
        "files_scanned": 0,
        "files_parsed": 0,
        "files_failed": 0,
        "internal_nodes_count": 0,
        "external_nodes_count": 0,
        "unresolved_nodes_count": 0,
        "total_nodes_count": 0,
        "total_edges_count": 0,
        "internal_edges_count": 0,
        "external_edges_count": 0,
        "unresolved_edges_count": 0,
        "truncated": False,
        "language_counts": {},
        "circular_dependencies": [],
        "nodes": [],
        "edges": [],
    }


def _atomic_write_json(target_path: Path, payload: dict[str, Any]) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp_path, target_path)


@lru_cache(maxsize=16)
def _load_persisted_graph_cached(
    graph_path_str: str,
    mtime_ns: int,
    size_bytes: int,
) -> dict[str, Any]:
    _ = (mtime_ns, size_bytes)
    payload = json.loads(Path(graph_path_str).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Persisted dependency graph JSON is not an object.")
    return payload


def clear_dependency_graph_caches() -> None:
    """Clear in-memory persisted dependency graph LRU cache."""
    with _CACHE_LOCK:
        _load_persisted_graph_cached.cache_clear()


def invalidate_repository_dependency_graph(repo_id: str, settings: Settings) -> None:
    """Remove persisted graph state before re-indexing so stale data is never exposed."""
    try:
        paths = resolve_repository_paths(repo_id, settings)
    except AppError:
        return
    graph_path = resolve_dependency_graph_path(paths)
    lock = _get_graph_lock(paths.repository_id)
    with lock:
        try:
            graph_path.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning(
                "Could not clear previous dependency graph for '%s': %s",
                paths.repository_id,
                type(exc).__name__,
            )
        clear_dependency_graph_caches()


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


def refresh_repository_dependency_graph(
    paths: ResolvedRepositoryPaths,
    settings: Settings,
    *,
    head_sha: str | None = None,
) -> dict[str, Any]:
    """Extract and persist fresh dependency graph for a repository working tree."""
    _ = settings
    graph_path = resolve_dependency_graph_path(paths)
    lock = _get_graph_lock(paths.repository_id)
    with lock:
        if not paths.repo_dir.exists() or not paths.repo_dir.is_dir():
            payload = _build_status_only_payload(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                graph_status="unavailable",
                message=(
                    f"Source working tree for repository '{paths.repository_id}' is not present locally."
                ),
            )
            _atomic_write_json(graph_path, payload)
            clear_dependency_graph_caches()
            return payload

        try:
            extraction = extract_repository_dependencies(paths.repo_dir)
            payload = build_graph_payload_from_extraction(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                extraction=extraction,
            )
        except Exception as exc:
            safe_err = redact_sensitive_text(str(exc)) or type(exc).__name__
            logger.warning(
                "Dependency graph extraction failed for '%s': %s",
                paths.repository_id,
                safe_err,
            )
            payload = _build_status_only_payload(
                repository_id=paths.repository_id,
                head_sha=head_sha,
                graph_status="failed",
                message=f"Dependency extraction failed safely: {safe_err[:300]}",
            )

        _atomic_write_json(graph_path, payload)
        clear_dependency_graph_caches()
        return payload


def _apply_query_filters(
    payload: dict[str, Any],
    *,
    include_external: bool,
    include_unresolved: bool,
    limit_nodes: int,
    limit_edges: int,
) -> dict[str, Any]:
    raw_edges: list[dict[str, Any]] = list(payload.get("edges") or [])
    raw_nodes: list[dict[str, Any]] = list(payload.get("nodes") or [])

    if payload.get("graph_status") in {"unavailable", "failed", "empty"} and not raw_edges:
        return dict(payload)

    allowed_edge_statuses = {"internal"}
    if include_external:
        allowed_edge_statuses.add("external")
    if include_unresolved:
        allowed_edge_statuses.add("unresolved")

    filtered_edges = [
        e for e in raw_edges if e.get("resolution_status") in allowed_edge_statuses
    ]
    active_node_ids: set[str] = set()
    for e in filtered_edges:
        active_node_ids.add(str(e["source"]))
        active_node_ids.add(str(e["target"]))

    allowed_node_kinds = {"internal_file"}
    if include_external:
        allowed_node_kinds.add("external_package")
    if include_unresolved:
        allowed_node_kinds.add("unresolved_target")

    filtered_nodes = [
        n
        for n in raw_nodes
        if n.get("node_kind") in allowed_node_kinds and n.get("id") in active_node_ids
    ]

    # Recompute view-consistent node degree counts when external/unresolved filters change edge set.
    if not (include_external and include_unresolved):
        inc_map: dict[str, int] = defaultdict(int)
        out_map: dict[str, int] = defaultdict(int)
        for e in filtered_edges:
            out_map[str(e["source"])] += 1
            inc_map[str(e["target"])] += 1
        recomputed_nodes: list[dict[str, Any]] = []
        for n in filtered_nodes:
            nid = str(n["id"])
            inc = inc_map.get(nid, 0)
            out = out_map.get(nid, 0)
            recomputed_nodes.append(
                {
                    **n,
                    "incoming_count": inc,
                    "outgoing_count": out,
                    "dependency_count": inc + out,
                }
            )
        filtered_nodes = recomputed_nodes

    total_nodes = len(filtered_nodes)
    total_edges = len(filtered_edges)

    bounded_nodes = filtered_nodes[:limit_nodes]
    kept_node_ids = {str(n["id"]) for n in bounded_nodes}
    candidate_edges = [
        e
        for e in filtered_edges
        if str(e["source"]) in kept_node_ids and str(e["target"]) in kept_node_ids
    ]
    bounded_edges = candidate_edges[:limit_edges]
    truncated = len(bounded_nodes) < total_nodes or len(bounded_edges) < total_edges

    internal_nodes_count = sum(1 for n in filtered_nodes if n.get("node_kind") == "internal_file")
    external_nodes_count = sum(1 for n in filtered_nodes if n.get("node_kind") == "external_package")
    unresolved_nodes_count = sum(1 for n in filtered_nodes if n.get("node_kind") == "unresolved_target")
    internal_edges_count = sum(1 for e in filtered_edges if e.get("resolution_status") == "internal")
    external_edges_count = sum(1 for e in filtered_edges if e.get("resolution_status") == "external")
    unresolved_edges_count = sum(1 for e in filtered_edges if e.get("resolution_status") == "unresolved")

    if not filtered_edges and payload.get("graph_status") == "ready":
        view_status = "empty"
        view_message = "No dependencies match the selected visibility filters."
    else:
        view_status = str(payload.get("graph_status") or "ready")
        view_message = payload.get("message")

    return {
        **payload,
        "graph_status": view_status,
        "message": view_message,
        "internal_nodes_count": internal_nodes_count,
        "external_nodes_count": external_nodes_count,
        "unresolved_nodes_count": unresolved_nodes_count,
        "total_nodes_count": total_nodes,
        "total_edges_count": total_edges,
        "internal_edges_count": internal_edges_count,
        "external_edges_count": external_edges_count,
        "unresolved_edges_count": unresolved_edges_count,
        "truncated": truncated,
        "nodes": bounded_nodes,
        "edges": bounded_edges,
    }


def get_repository_dependency_graph(
    repo_id: str,
    *,
    settings: Settings,
    include_external: bool = True,
    include_unresolved: bool = True,
    limit_nodes: int = 500,
    limit_edges: int = 2000,
) -> dict[str, Any]:
    """Retrieve persisted (or lazily materialized) repository dependency graph safely."""
    clean_id = validate_repo_id(repo_id)
    paths = resolve_repository_paths(clean_id, settings)

    if not paths.is_baseline_corpus and paths.indexing_status != "ready":
        raise AppError(
            code="repository_not_ready",
            message=(
                f"Repository '{paths.repository_id}' is currently '{paths.indexing_status}'. "
                "Dependency graph data will be available once indexing completes."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    expected_sha = _expected_head_sha(paths, settings)
    graph_path = resolve_dependency_graph_path(paths)
    lock = _get_graph_lock(paths.repository_id)

    payload: dict[str, Any] | None = None
    with lock:
        if graph_path.exists():
            try:
                stat_res = graph_path.stat()
                with _CACHE_LOCK:
                    cached = _load_persisted_graph_cached(
                        str(graph_path),
                        int(stat_res.st_mtime_ns),
                        int(stat_res.st_size),
                    )
                cached_sha = cached.get("head_sha")
                cached_ver = cached.get("extractor_version")
                cached_status = cached.get("graph_status")
                # Never return stale graph data from an older commit SHA or older extractor schema.
                if cached_ver == _EXTRACTOR_VERSION and (
                    expected_sha is None or cached_sha == expected_sha
                ):
                    payload = cached
                elif cached_status == "failed":
                    payload = None
            except (OSError, ValueError) as exc:
                logger.warning(
                    "Invalid persisted dependency graph for '%s'; rebuilding: %s",
                    paths.repository_id,
                    type(exc).__name__,
                )
                payload = None

        if payload is None:
            payload = refresh_repository_dependency_graph(
                paths,
                settings,
                head_sha=expected_sha,
            )

    return _apply_query_filters(
        payload,
        include_external=include_external,
        include_unresolved=include_unresolved,
        limit_nodes=limit_nodes,
        limit_edges=limit_edges,
    )
