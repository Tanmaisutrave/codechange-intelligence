"""Backend API, classification, caching, lifecycle, and security tests for file risks (Phase 2)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app
from app.ml.file_risk_analyzer import FORMULA_VERSION
from app.services.file_risk_service import (
    clear_file_risk_caches,
    map_score_to_category,
    resolve_file_risk_path,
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
    clear_file_risk_caches()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def _build_classified_git_repo(repo_dir: Path) -> str:
    """Create a real git repo spanning HIGH, MEDIUM, LOW, and UNAVAILABLE files."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Dev One"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev1@example.com"], cwd=str(repo_dir), check=True, capture_output=True)

    (repo_dir / "src").mkdir()
    (repo_dir / "src" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "src" / "leaf.py").write_text("FLAG = True\n", encoding="utf-8")
    (repo_dir / "src" / "widget.ts").write_text(
        "export function check(x: number): number {\n"
        "  if (x > 10) {\n"
        "    for (let i = 0; i < x; i++) {\n"
        "      if (i % 2 === 0) return i;\n"
        "    }\n"
        "  }\n"
        "  return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    (repo_dir / "README.md").write_text("# Sample Project\n", encoding="utf-8")

    # High complexity core.py edited across many commits & multiple authors -> HIGH tier
    lines = ["def evaluate(data):"]
    for idx in range(24):
        lines.append(f"    if data > {idx}:")
        lines.append(f"        return {idx}")
    lines.append("    return -1")
    (repo_dir / "src" / "core.py").write_text("\n".join(lines) + "\n", encoding="utf-8")

    git_commit(repo_dir, "feat: initial tree", timestamp_iso="2025-05-01T10:00:00Z")

    # Repeated commits by multiple authors on core.py + moderate edits on widget.ts
    for i in range(1, 7):
        subprocess.run(
            ["git", "config", "user.name", f"Dev {i}"], cwd=str(repo_dir), check=True, capture_output=True
        )
        subprocess.run(
            ["git", "config", "user.email", f"dev{i}@example.com"],
            cwd=str(repo_dir),
            check=True,
            capture_output=True,
        )
        extra_block = "\n".join(
            f"# rev {i} branch {j}\ndef fn_{i}_{j}(v):\n    if v > {j} and v < {j + 100}:\n        return v\n    return 0"
            for j in range(4)
        )
        (repo_dir / "src" / "core.py").write_text(
            "\n".join(lines) + "\n" + extra_block + "\n", encoding="utf-8"
        )
        if i <= 2:
            (repo_dir / "src" / "widget.ts").write_text(
                (repo_dir / "src" / "widget.ts").read_text(encoding="utf-8")
                + f"export const v{i} = {i};\n",
                encoding="utf-8",
            )
        last_sha = git_commit(
            repo_dir,
            f"refactor: iteration {i}",
            timestamp_iso=f"2025-05-{5 + i:02d}T10:00:00Z",
        )
    return last_sha


def test_category_mapping_boundaries() -> None:
    assert map_score_to_category(None) == "UNAVAILABLE"
    assert map_score_to_category(70.0) == "HIGH"
    assert map_score_to_category(45.0) == "HIGH"
    assert map_score_to_category(44.99) == "MEDIUM"
    assert map_score_to_category(22.0) == "MEDIUM"
    assert map_score_to_category(21.99) == "LOW"
    assert map_score_to_category(0.0) == "LOW"


def test_file_risk_api_classification_filtering_search_sorting_pagination_and_caching(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "risk_repo"
    head_sha = _build_classified_git_repo(src)
    settings = _make_settings(tmp_path)

    res = onboard_repository(
        repository_url=str(src),
        settings=settings,
        display_name="Risk Repo",
        run_async=False,
    )
    repo_id = res["repository"]["repository_id"]
    assert res["status"]["indexing_status"] == "ready"

    paths = resolve_repository_paths(repo_id, settings)
    risk_file = resolve_file_risk_path(paths)
    assert risk_file.exists()

    # Subsequent GET requests must serve persisted/cached JSON without re-running analyzer
    def _fail_if_recomputed(*_args, **_kwargs):
        raise AssertionError("analyze_repository_file_risks must not run on GET cache hit")

    monkeypatch.setattr(
        "app.services.file_risk_service.analyze_repository_file_risks",
        _fail_if_recomputed,
    )

    with _client_for(settings) as client:
        r = client.get(f"/api/v1/repositories/{repo_id}/file-risks")
        assert r.status_code == 200
        body = r.json()

        assert body["repository_id"] == repo_id
        assert body["head_sha"] == head_sha
        assert body["analysis_status"] == "ready"
        assert body["formula_version"] == FORMULA_VERSION
        assert body["indicator_type"] == "heuristic_static_historical_indicator"
        assert "baseline_v1_68" in body["model_scope_note"]
        assert body["total_files"] == 5
        assert (
            body["high_risk_count"]
            + body["medium_risk_count"]
            + body["low_risk_count"]
            + body["unavailable_count"]
            == body["total_files"]
        )
        assert body["high_risk_count"] >= 1
        assert body["medium_risk_count"] >= 1
        assert body["low_risk_count"] >= 1
        assert body["unavailable_count"] >= 1  # README.md

        by_path = {f["file_path"]: f for f in body["files"]}
        assert by_path["src/core.py"]["risk_category"] == "HIGH"
        assert by_path["src/widget.ts"]["risk_category"] == "MEDIUM"
        assert by_path["src/leaf.py"]["risk_category"] == "LOW"
        assert by_path["README.md"]["risk_category"] == "UNAVAILABLE"
        assert by_path["README.md"]["risk_score"] is None
        assert len(by_path["src/core.py"]["supporting_factors"]) >= 2

        # Filter by risk_category
        r_high = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"risk_category": "HIGH"},
        )
        assert r_high.status_code == 200
        assert all(f["risk_category"] == "HIGH" for f in r_high.json()["files"])
        assert r_high.json()["filtered_count"] == body["high_risk_count"]

        r_unavail = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"risk_category": "UNAVAILABLE"},
        )
        assert r_unavail.status_code == 200
        assert r_unavail.json()["files"][0]["file_path"] == "README.md"

        # Invalid risk category returns 422 validation error
        r_bad_cat = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"risk_category": "INVALID"},
        )
        assert r_bad_cat.status_code == 422

        # Filename / path search
        r_search = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"search": "widget"},
        )
        assert r_search.status_code == 200
        assert [f["file_path"] for f in r_search.json()["files"]] == ["src/widget.ts"]

        # Language filter
        r_lang = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"language": "TypeScript"},
        )
        assert r_lang.status_code == 200
        assert [f["file_path"] for f in r_lang.json()["files"]] == ["src/widget.ts"]

        # Sorting asc puts LOW first and keeps UNAVAILABLE last
        r_asc = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"sort_by": "risk_score", "sort_order": "asc"},
        )
        assert r_asc.status_code == 200
        asc_paths = [f["file_path"] for f in r_asc.json()["files"]]
        assert asc_paths[-1] == "README.md"
        assert asc_paths[0] in {"src/__init__.py", "src/leaf.py"}

        # Pagination & truncation metadata
        r_page = client.get(
            f"/api/v1/repositories/{repo_id}/file-risks",
            params={"limit": 2, "offset": 1},
        )
        assert r_page.status_code == 200
        p_body = r_page.json()
        assert p_body["returned_count"] == 2
        assert p_body["offset"] == 1
        assert p_body["has_more"] is True
        assert p_body["truncated"] is True


def test_missing_not_ready_unavailable_and_security_validation(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    registry = RepositoryRegistry(settings.repositories_dir)
    registry.upsert_entry(
        "acme-indexing",
        {
            "full_name": "acme/indexing",
            "repository_url": "https://github.com/acme/indexing",
            "indexing_status": "indexing",
        },
    )
    registry.upsert_entry(
        "acme-no_data",
        {
            "full_name": "acme/no_data",
            "repository_url": "https://github.com/acme/no_data",
            "indexing_status": "ready",
            "head_sha": "a" * 40,
        },
    )

    with _client_for(settings) as client:
        # Security / invalid repo ID
        r_bad = client.get("/api/v1/repositories/bad$id!/file-risks")
        assert r_bad.status_code == 400
        assert r_bad.json()["error"]["code"] == "invalid_repository_id"

        # Missing repository
        r_missing = client.get("/api/v1/repositories/does-not-exist/file-risks")
        assert r_missing.status_code == 404
        assert r_missing.json()["error"]["code"] == "repository_not_found"

        # Repository still indexing -> 409
        r_not_ready = client.get("/api/v1/repositories/acme-indexing/file-risks")
        assert r_not_ready.status_code == 409
        assert r_not_ready.json()["error"]["code"] == "repository_not_ready"

        # Ready repository lacking both commits.jsonl and working tree -> unavailable
        r_unavail = client.get("/api/v1/repositories/acme-no_data/file-risks")
        assert r_unavail.status_code == 200
        assert r_unavail.json()["analysis_status"] == "unavailable"
        assert r_unavail.json()["files"] == []


def test_reindex_refreshes_file_risks_and_blocks_stale_or_failed_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "evolving_risk_repo"
    src.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=str(src), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Dev"], cwd=str(src), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@example.com"], cwd=str(src), check=True, capture_output=True)
    (src / "mod.py").write_text("X = 1\n", encoding="utf-8")
    c1 = git_commit(src, "feat: init", timestamp_iso="2025-05-01T10:00:00Z")

    settings = _make_settings(tmp_path)
    repo_id = onboard_repository(repository_url=str(src), settings=settings, run_async=False)[
        "repository"
    ]["repository_id"]

    with _client_for(settings) as client:
        b1 = client.get(f"/api/v1/repositories/{repo_id}/file-risks").json()
        assert b1["head_sha"] == c1
        assert b1["total_files"] == 1
        score_1 = b1["files"][0]["risk_score"]

    # Add a new file + more churn & complexity, then re-index
    (src / "added.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    (src / "mod.py").write_text(
        "def calc(n):\n"
        "    if n > 0:\n"
        "        for i in range(n):\n"
        "            if i % 2 == 0:\n"
        "                return i\n"
        "    return 0\n",
        encoding="utf-8",
    )
    c2 = git_commit(src, "feat: add module and branching logic", timestamp_iso="2025-05-05T10:00:00Z")

    reindexed = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert reindexed["indexing_status"] == "ready"
    assert reindexed["head_sha"] == c2

    with _client_for(settings) as client:
        b2 = client.get(f"/api/v1/repositories/{repo_id}/file-risks").json()
        assert b2["head_sha"] == c2
        assert b2["total_files"] == 2
        mod_2 = next(f for f in b2["files"] if f["file_path"] == "mod.py")
        assert mod_2["metrics"]["commit_count"] == 2
        assert mod_2["risk_score"] > score_1

    # Delete added.py and re-index -> deleted file must not linger as an active high/low file
    subprocess.run(["git", "rm", "added.py"], cwd=str(src), check=True, capture_output=True)
    c_del = git_commit(src, "chore: remove added module", timestamp_iso="2025-05-05T12:00:00Z")
    reindexed_del = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert reindexed_del["indexing_status"] == "ready"
    assert reindexed_del["head_sha"] == c_del

    with _client_for(settings) as client:
        b_del = client.get(f"/api/v1/repositories/{repo_id}/file-risks").json()
        assert b_del["head_sha"] == c_del
        assert b_del["total_files"] == 1
        assert [f["file_path"] for f in b_del["files"]] == ["mod.py"]

    # Persisted file with mismatched SHA must be rebuilt rather than serving stale scores
    paths = resolve_repository_paths(repo_id, settings)
    risk_path = resolve_file_risk_path(paths)
    tampered = json.loads(risk_path.read_text(encoding="utf-8"))
    tampered["head_sha"] = "0" * 40
    tampered["files"] = []
    risk_path.write_text(json.dumps(tampered), encoding="utf-8")
    clear_file_risk_caches()

    with _client_for(settings) as client:
        b_rebuilt = client.get(f"/api/v1/repositories/{repo_id}/file-risks").json()
        assert b_rebuilt["head_sha"] == c_del
        assert b_rebuilt["total_files"] == 1

    # Simulated risk analysis failure during re-index records failed cleanly without corrupting indexing
    (src / "added.py").write_text("def hello():\n    return 'updated'\n", encoding="utf-8")
    c3 = git_commit(src, "fix: tweak hello", timestamp_iso="2025-05-06T10:00:00Z")

    def _boom(*_args, **_kwargs):
        raise RuntimeError("risk analysis failure ghp_secretTokenValue999")

    monkeypatch.setattr(
        "app.services.file_risk_service.analyze_repository_file_risks",
        _boom,
    )
    res_fail_risk = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert res_fail_risk["indexing_status"] == "ready"
    assert res_fail_risk["head_sha"] == c3

    with _client_for(settings) as client:
        r_failed = client.get(f"/api/v1/repositories/{repo_id}/file-risks")
        assert r_failed.status_code == 200
        body_failed = r_failed.json()
        assert body_failed["analysis_status"] == "failed"
        assert body_failed["files"] == []
        assert body_failed["head_sha"] == c3
        assert "ghp_" not in (body_failed["message"] or "")
