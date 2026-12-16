"""Backend API, storage, caching, and re-index lifecycle tests for dependency graphs (Phase 2)."""

from __future__ import annotations

from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.dependency_graph_service import (
    clear_dependency_graph_caches,
    resolve_dependency_graph_path,
)
from app.services.repository_index_service import (
    clear_repository_index_caches,
    resolve_repository_paths,
)
from app.services.repository_onboarding_service import (
    onboard_repository,
    trigger_reindex_repository,
)
from storage.repository_registry import RepositoryRegistry
from tests.conftest import git_commit


def _make_git_repo(repo_dir: Path, files: dict[str, str], *, message: str = "feat: init") -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Graph Tester"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "graph@example.com"], cwd=str(repo_dir), check=True, capture_output=True)
    for rel, content in files.items():
        fpath = repo_dir / rel
        fpath.parent.mkdir(parents=True, exist_ok=True)
        fpath.write_text(content, encoding="utf-8")
    return git_commit(repo_dir, message, timestamp_iso="2025-04-01T10:00:00Z")


def _make_settings(tmp_path: Path) -> Settings:
    data_dir = tmp_path / "data"
    (data_dir / "processed" / "fastapi" / "features").mkdir(parents=True, exist_ok=True)
    return Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=tmp_path / "storage",
        allow_local_test_repos=True,
    )


def _client_for(settings: Settings) -> TestClient:
    clear_repository_index_caches()
    clear_dependency_graph_caches()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def test_valid_graph_response_structure_filters_bounds_and_no_rescan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "poly_service"
    c1 = _make_git_repo(
        src,
        {
            "src/pkg/__init__.py": "",
            "src/pkg/db.py": "import sqlite3\n",
            "src/pkg/api.py": (
                "import os\n"
                "import os\n"
                "from . import db, ghost\n"
                "from .db import sqlite3\n"
            ),
            "tests/test_api.py": "from pkg import api\n",
        },
    )

    settings = _make_settings(tmp_path)
    res = onboard_repository(
        repository_url=str(src),
        settings=settings,
        display_name="Poly Service",
        run_async=False,
    )
    repo_id = res["repository"]["repository_id"]
    assert res["status"]["indexing_status"] == "ready"

    # Verify dependency_graph.json was generated during indexing
    paths = resolve_repository_paths(repo_id, settings)
    graph_file = resolve_dependency_graph_path(paths)
    assert graph_file.exists()

    # Subsequent GET requests must serve persisted/cached graph without re-scanning repo
    def _fail_if_rescanned(_repo_dir: Path):
        raise AssertionError("extract_repository_dependencies must not run on GET cache hit")

    monkeypatch.setattr(
        "app.services.dependency_graph_service.extract_repository_dependencies",
        _fail_if_rescanned,
    )

    with _client_for(settings) as client:
        r = client.get(f"/api/v1/repositories/{repo_id}/dependencies")
        assert r.status_code == 200
        body = r.json()

        assert body["repository_id"] == repo_id
        assert body["head_sha"] == c1
        assert body["graph_status"] == "ready"
        assert body["internal_edges_count"] == 2
        assert body["external_edges_count"] == 2
        assert body["unresolved_edges_count"] == 1
        assert body["total_edges_count"] == 5

        nodes_by_id = {n["id"]: n for n in body["nodes"]}
        assert len(nodes_by_id) == len(body["nodes"])
        edge_ids = [e["id"] for e in body["edges"]]
        assert len(edge_ids) == len(set(edge_ids))

        # Required node fields & internal vs external/unresolved distinction
        api_node = nodes_by_id["file:src/pkg/api.py"]
        assert api_node["node_kind"] == "internal_file"
        assert api_node["file_path"] == "src/pkg/api.py"
        assert api_node["file_name"] == "api.py"
        assert api_node["language"] == "Python"
        assert api_node["file_type"] == "source"
        assert api_node["outgoing_count"] == 3  # db.py, os, .ghost (deduplicated)
        assert api_node["incoming_count"] == 1  # tests/test_api.py
        assert api_node["dependency_count"] == 4

        test_node = nodes_by_id["file:tests/test_api.py"]
        assert test_node["file_type"] == "test"

        ext_os = nodes_by_id["ext:python:os"]
        assert ext_os["node_kind"] == "external_package"
        assert ext_os["file_type"] == "external_package"

        unres = nodes_by_id["unresolved:python:.ghost"]
        assert unres["node_kind"] == "unresolved_target"
        assert unres["file_type"] == "unresolved"

        # Verify visibility filter exclude external + unresolved
        r_int = client.get(
            f"/api/v1/repositories/{repo_id}/dependencies",
            params={"include_external": False, "include_unresolved": False},
        )
        assert r_int.status_code == 200
        b_int = r_int.json()
        assert b_int["total_edges_count"] == 2
        assert all(n["node_kind"] == "internal_file" for n in b_int["nodes"])

        # Verify bounded response flag (`truncated`)
        r_trunc = client.get(
            f"/api/v1/repositories/{repo_id}/dependencies",
            params={"limit_nodes": 2, "limit_edges": 1},
        )
        assert r_trunc.status_code == 200
        assert r_trunc.json()["truncated"] is True
        assert len(r_trunc.json()["nodes"]) <= 2
        assert len(r_trunc.json()["edges"]) <= 1


def test_empty_graph_and_missing_checkout_unavailable(tmp_path: Path) -> None:
    src = tmp_path / "docs_only"
    _make_git_repo(src, {"README.md": "# No imports here\n", "main.py": "VALUE = 42\n"})

    settings = _make_settings(tmp_path)
    res = onboard_repository(repository_url=str(src), settings=settings, run_async=False)
    repo_id = res["repository"]["repository_id"]

    with _client_for(settings) as client:
        r = client.get(f"/api/v1/repositories/{repo_id}/dependencies")
        assert r.status_code == 200
        body = r.json()
        assert body["graph_status"] == "empty"
        assert body["nodes"] == []
        assert body["edges"] == []
        assert body["total_edges_count"] == 0
        assert "No import dependencies" in (body["message"] or "")

    # Also check lazy unavailable state if persisted file + repo dir are missing
    paths = resolve_repository_paths(repo_id, settings)
    resolve_dependency_graph_path(paths).unlink(missing_ok=True)
    for item in sorted(paths.repo_dir.rglob("*"), reverse=True):
        if item.is_file():
            item.chmod(0o666)
            item.unlink()
        elif item.is_dir():
            item.chmod(0o777)
            item.rmdir()
    paths.repo_dir.rmdir()

    with _client_for(settings) as client:
        r_unavail = client.get(f"/api/v1/repositories/{repo_id}/dependencies")
        assert r_unavail.status_code == 200
        assert r_unavail.json()["graph_status"] == "unavailable"
        assert r_unavail.json()["nodes"] == []


def test_invalid_repo_id_and_unindexed_repositories(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    registry = RepositoryRegistry(settings.repositories_dir)
    registry.upsert_entry(
        "acme-pending_repo",
        {
            "full_name": "acme/pending_repo",
            "repository_url": "https://github.com/acme/pending_repo",
            "indexing_status": "pending",
        },
    )

    with _client_for(settings) as client:
        r_invalid = client.get("/api/v1/repositories/bad$id!/dependencies")
        assert r_invalid.status_code == 400
        assert r_invalid.json()["error"]["code"] == "invalid_repository_id"

        r_missing = client.get("/api/v1/repositories/does-not-exist/dependencies")
        assert r_missing.status_code == 404
        assert r_missing.json()["error"]["code"] == "repository_not_found"

        r_pending = client.get("/api/v1/repositories/acme-pending_repo/dependencies")
        assert r_pending.status_code == 409
        assert r_pending.json()["error"]["code"] == "repository_not_ready"


def test_multiple_repositories_and_circular_dependencies_isolated(tmp_path: Path) -> None:
    src_a = tmp_path / "repo_alpha"
    _make_git_repo(
        src_a,
        {
            "a.ts": "import { b } from './b';\nexport const a = b;\n",
            "b.ts": "import { a } from './a';\nexport const b = a;\n",
        },
    )
    src_b = tmp_path / "repo_beta"
    _make_git_repo(
        src_b,
        {
            "go.mod": "module github.com/acme/beta\n\ngo 1.22\n",
            "main.go": 'package main\nimport "fmt"\nfunc main() { fmt.Println("ok") }\n',
        },
    )

    settings = _make_settings(tmp_path)
    id_a = onboard_repository(repository_url=str(src_a), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]
    id_b = onboard_repository(repository_url=str(src_b), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]

    with _client_for(settings) as client:
        ga = client.get(f"/api/v1/repositories/{id_a}/dependencies").json()
        gb = client.get(f"/api/v1/repositories/{id_b}/dependencies").json()

        assert ga["repository_id"] == id_a
        assert ga["circular_dependencies"] == [["a.ts", "b.ts"]]
        assert all(n["language"] == "TypeScript" for n in ga["nodes"])

        assert gb["repository_id"] == id_b
        assert gb["circular_dependencies"] == []
        assert any(n["id"] == "ext:go:fmt" for n in gb["nodes"])
        assert all(n["id"] != "file:a.ts" for n in gb["nodes"])


def test_reindex_refreshes_graph_and_failed_reindex_never_exposes_stale_data(
    tmp_path: Path,
) -> None:
    src = tmp_path / "evolving_repo"
    c1 = _make_git_repo(src, {"app.py": "import os\n"})

    settings = _make_settings(tmp_path)
    repo_id = onboard_repository(repository_url=str(src), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]

    with _client_for(settings) as client:
        g1 = client.get(f"/api/v1/repositories/{repo_id}/dependencies").json()
        assert g1["head_sha"] == c1
        assert g1["internal_edges_count"] == 0

    # Add a new internal module + commit, then re-index
    (src / "helper.py").write_text("X = 1\n", encoding="utf-8")
    (src / "app.py").write_text("import os\nimport helper\n", encoding="utf-8")
    c2 = git_commit(src, "feat: add helper module", timestamp_iso="2025-04-02T10:00:00Z")

    reindexed = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert reindexed["indexing_status"] == "ready"
    assert reindexed["head_sha"] == c2

    with _client_for(settings) as client:
        g2 = client.get(f"/api/v1/repositories/{repo_id}/dependencies").json()
        assert g2["head_sha"] == c2
        assert g2["internal_edges_count"] == 1
        assert any(e["target"] == "file:helper.py" for e in g2["edges"])

    # Simulate failed re-index after moving source dir away: stale graph must be invalidated & blocked
    backup_src = tmp_path / "evolving_repo_moved"
    src.rename(backup_src)
    failed_status = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert failed_status["indexing_status"] == "failed"

    paths = resolve_repository_paths(repo_id, settings)
    assert not resolve_dependency_graph_path(paths).exists()

    with _client_for(settings) as client:
        r_stale_blocked = client.get(f"/api/v1/repositories/{repo_id}/dependencies")
        assert r_stale_blocked.status_code == 409
        assert r_stale_blocked.json()["error"]["code"] == "repository_not_ready"


def test_failed_extraction_preserves_indexing_and_prevents_stale_graph(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "fail_extract_repo"
    _make_git_repo(src, {"app.py": "import os\n"})

    settings = _make_settings(tmp_path)
    repo_id = onboard_repository(repository_url=str(src), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]

    # First graph is ready with 1 edge
    with _client_for(settings) as client:
        assert client.get(f"/api/v1/repositories/{repo_id}/dependencies").json()["total_edges_count"] == 1

    # Add a commit and simulate graph extraction crash during re-index
    (src / "app.py").write_text("import json\n", encoding="utf-8")
    c2 = git_commit(src, "feat: swap import", timestamp_iso="2025-04-03T10:00:00Z")

    def _boom(_repo_dir: Path):
        raise RuntimeError("simulated parser crash with token ghp_secret1234567890")

    monkeypatch.setattr(
        "app.services.dependency_graph_service.extract_repository_dependencies",
        _boom,
    )
    reindexed = trigger_reindex_repository(repo_id, settings, run_async=False)
    # Repository indexing & ML state stay healthy (`ready`), while graph marks failed cleanly
    assert reindexed["indexing_status"] == "ready"
    assert reindexed["head_sha"] == c2

    with _client_for(settings) as client:
        r = client.get(f"/api/v1/repositories/{repo_id}/dependencies")
        assert r.status_code == 200
        body = r.json()
        assert body["graph_status"] == "failed"
        assert body["head_sha"] == c2
        assert body["nodes"] == []
        assert body["edges"] == []
        assert "ghp_" not in (body["message"] or "")


def test_large_repository_bounded_api_performance(tmp_path: Path) -> None:
    import time

    src = tmp_path / "large_polyglot_repo"
    files: dict[str, str] = {"src/pkg/__init__.py": ""}
    for i in range(60):
        nxt = (i + 1) % 60
        files[f"src/pkg/m_{i}.py"] = f"import os\nfrom . import m_{nxt}\n"
    for i in range(60):
        nxt = (i + 1) % 60
        files[f"web/c_{i}.ts"] = f"import React from 'react';\nimport {{ x{nxt} }} from './c_{nxt}';\nexport const x{i} = {i};\n"

    _make_git_repo(src, files)
    settings = _make_settings(tmp_path)
    repo_id = onboard_repository(repository_url=str(src), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]

    with _client_for(settings) as client:
        t0 = time.perf_counter()
        r = client.get(
            f"/api/v1/repositories/{repo_id}/dependencies",
            params={"limit_nodes": 50, "limit_edges": 120},
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert r.status_code == 200
        body = r.json()
        assert body["graph_status"] == "ready"
        assert body["files_scanned"] == 121
        assert body["truncated"] is True
        assert len(body["nodes"]) <= 50
        assert len(body["edges"]) <= 120
        assert len(body["circular_dependencies"]) == 2
        assert elapsed_ms < 2000.0
