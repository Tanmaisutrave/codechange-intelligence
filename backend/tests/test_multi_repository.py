from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
import os
from pathlib import Path
import stat
import subprocess
import threading

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.security import validate_repo_id, validate_supported_git_hosting_url
from app.main import create_app
from app.services.explanation_service import clear_explanation_caches
from app.services.prediction_service import (
    _get_prediction_bundle,
    _load_indexed_features_map,
)
from app.services.repository_index_service import clear_repository_index_caches
from app.services.repository_onboarding_service import (
    onboard_repository,
    trigger_reindex_repository,
    wait_for_onboarding_job,
)
from ml.datasets.git_extractor import (
    GitExtractionError,
    clone_remote_repository_safely,
    extract_commits,
    is_valid_git_repo,
    safe_remove_managed_dir,
    update_or_clone_repository_safely,
)
from ml.features.feature_builder import (
    FEATURE_SCHEMA_DEFINITIONS,
    build_commit_feature_dataset,
)
from ml.features.inference_builder import build_inference_feature_dataset
from ml.training.pipeline import run_training_pipeline
from storage.repository_registry import ACTIVE_JOBS, REGISTRY_LOCK, RepositoryRegistry
from tests.conftest import git_commit
from tests.test_prediction_api import _clear_caches


def _make_full_68_feature_training_dataset(repo_dir: Path, n_commits: int = 24) -> tuple[list[dict], list[str]]:
    """Create a real multi-commit Git history and extract all 68 Phase 8.5 features."""
    py_file = repo_dir / "service.py"
    for idx in range(n_commits):
        py_file.write_text(
            f"def compute_{idx}(x):\n    if x > {idx}:\n        return x * 2\n    return x\n",
            encoding="utf-8",
        )
        msg = "fix: edge guard" if idx % 6 == 0 and idx > 0 else f"feat: step {idx}"
        git_commit(repo_dir, msg, timestamp_iso=f"2025-01-{(idx % 25) + 1:02d}T10:{idx % 24:02d}:00Z")

    commits = extract_commits(repo_dir, repository_id="fastapi")
    labels_by_sha: dict[str, dict] = {}
    for i, c in enumerate(commits):
        lbl = 1 if i % 5 == 0 else 0
        labels_by_sha[c.commit_sha] = {
            "repository_id": "fastapi",
            "commit_sha": c.commit_sha,
            "label": lbl,
            "confidence": "verified_szz" if lbl == 1 else "proxy_negative",
            "label_status": "bug_inducing" if lbl == 1 else "clean",
            "reason": "test_fixture",
            "observation_end_utc": "2026-01-01T00:00:00+00:00",
        }
    recs, schema_defs = build_commit_feature_dataset(
        commits=commits,
        labels_by_sha=labels_by_sha,
        repo_dir=repo_dir,
    )
    cols = [d["name"] for d in schema_defs]
    assert cols == [d["name"] for d in FEATURE_SCHEMA_DEFINITIONS]
    assert len(cols) == 68
    return recs, cols


def test_supported_git_url_validation_and_malicious_inputs() -> None:
    canon, full, rid, host = validate_supported_git_hosting_url(
        "https://github.com/Pallets/ItsDangerous.git"
    )
    assert canon == "https://github.com/Pallets/ItsDangerous.git"
    assert full == "Pallets/ItsDangerous"
    assert rid == "pallets-itsdangerous"
    assert host == "github.com"

    for bad_url in (
        "http://github.com/pallets/click",
        "https://gitlab.com/pallets/click",
        "https://user:ghp_secret123@github.com/pallets/click",
        "https://127.0.0.1/pallets/click",
        "https://192.168.1.10/pallets/click",
        "https://169.254.169.254/latest/meta-data",
        "https://localhost/pallets/click",
        "https://github.com/onlyowner",
        "https://github.com/owner/repo?token=abc",
        "https://github.com/owner/repo#frag",
        "https://github.com/../evil",
        "file:///etc/passwd",
        "ext::id",
        "--upload-pack=evil",
        "/local/filesystem/repo",
    ):
        with pytest.raises(AppError):
            validate_supported_git_hosting_url(bad_url)

    for bad_id in ("../evil", "..", "a/b", r"a\b", "-flag"):
        with pytest.raises(AppError):
            validate_repo_id(bad_id)


def test_clone_failure_timeout_and_registry_restart_recovery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=10)

    monkeypatch.setattr(subprocess, "run", fake_timeout)
    dest = tmp_path / "timeout_dest"
    with pytest.raises(GitExtractionError, match="timed out"):
        clone_remote_repository_safely(
            "https://github.com/octocat/Hello-World.git",
            dest,
            timeout_seconds=10,
        )
    assert not dest.exists()

    # Restart recovery: orphaned cloning/indexing states become failed cleanly
    reg_dir = tmp_path / "repositories"
    registry = RepositoryRegistry(reg_dir)
    registry.upsert_entry("orphan-repo", {"full_name": "a/b", "indexing_status": "cloning"})
    recovered = registry.get_entry("orphan-repo")
    assert recovered is not None
    assert recovered["indexing_status"] == "failed"
    assert "restarted" in recovered["error_message"].lower() or "restart" in recovered["error_message"].lower()


def test_inference_batch_matches_feature_builder_and_handles_non_python(tmp_path: Path) -> None:
    repo = tmp_path / "polyglot_repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Dev"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@example.com"], cwd=str(repo), check=True, capture_output=True)

    ts_file = repo / "index.ts"
    ts_file.write_text("export const x = 1;\n", encoding="utf-8")
    git_commit(repo, "feat: add ts module", timestamp_iso="2025-01-01T00:00:00Z")

    old_doc = repo / "notes.md"
    old_doc.write_text("hello\n", encoding="utf-8")
    bin_file = repo / "logo.bin"
    bin_file.write_bytes(b"\x00\x01\x02\x03")
    git_commit(repo, "docs: add readme and binary", timestamp_iso="2025-01-02T00:00:00Z")

    # Rename + delete in third commit
    old_doc.rename(repo / "README.md")
    ts_file.unlink()
    c_latest = git_commit(repo, "refactor: rename docs and drop old ts", timestamp_iso="2025-01-03T00:00:00Z")

    commits = extract_commits(repo, repository_id="poly")
    expected_cols = [d["name"] for d in FEATURE_SCHEMA_DEFINITIONS]
    inf_records, avail = build_inference_feature_dataset(
        commits=commits,
        repo_dir=repo,
        expected_feature_columns=expected_cols,
        repository_id="poly",
    )
    assert len(inf_records) == 3
    assert avail["python_ast_supported_commits"] == 0
    assert avail["python_ast_coverage_ratio"] == 0.0

    # Verify zero fabricated AST metrics on non-Python commits
    latest_rec = next(r for r in inf_records if r["commit_sha"] == c_latest)
    assert list(latest_rec["features"].keys()) == expected_cols
    assert latest_rec["features"]["ast_py_files_analyzed"] == 0
    assert latest_rec["features"]["ast_function_count_sum"] is None
    assert latest_rec["features"]["files_renamed"] == 1
    assert latest_rec["features"]["files_deleted"] == 1

    # Verify exact match with batch feature builder (zero future leakage)
    dummy_labels = {
        c.commit_sha: {"repository_id": "poly", "commit_sha": c.commit_sha, "label": "unknown"}
        for c in commits
    }
    batch_records, _ = build_commit_feature_dataset(
        commits=commits,
        labels_by_sha=dummy_labels,
        repo_dir=repo,
    )
    for ir, br in zip(inf_records, batch_records):
        assert ir["commit_sha"] == br["commit_sha"]
        assert ir["features"] == br["features"]


def test_end_to_end_multi_repo_onboarding_prediction_shap_history_and_isolation(
    tmp_path: Path,
) -> None:
    _clear_caches()
    clear_repository_index_caches()
    clear_explanation_caches()

    # 1. Build isolated baseline 'fastapi' corpus + 68-feature trained model
    base_repo_dir = tmp_path / "src_fastapi"
    base_repo_dir.mkdir()
    subprocess.run(["git", "init", "-b", "master"], cwd=str(base_repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "FastAPI Dev"], cwd=str(base_repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "fast@example.com"], cwd=str(base_repo_dir), check=True, capture_output=True)

    train_recs, feature_cols = _make_full_68_feature_training_dataset(base_repo_dir, n_commits=28)

    data_dir = tmp_path / "data"
    raw_fastapi = data_dir / "raw" / "fastapi"
    proc_fastapi = data_dir / "processed" / "fastapi" / "features"
    models_dir = tmp_path / "artifacts" / "models"
    storage_dir = tmp_path / "storage"
    raw_fastapi.mkdir(parents=True, exist_ok=True)
    proc_fastapi.mkdir(parents=True, exist_ok=True)

    fastapi_commits = extract_commits(base_repo_dir, repository_id="fastapi")
    fastapi_commits_path = raw_fastapi / "commits.jsonl"
    fastapi_commits_path.write_text(
        "\n".join(json.dumps(asdict(c)) for c in fastapi_commits) + "\n",
        encoding="utf-8",
    )
    fastapi_commits_before = fastapi_commits_path.read_bytes()

    feat_path = proc_fastapi / "commit_features.jsonl"
    feat_path.write_text("\n".join(json.dumps(r) for r in train_recs) + "\n", encoding="utf-8")
    run_training_pipeline(
        repo_id="fastapi",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=models_dir,
        random_state=42,
    )

    # 2. Create a separate external repository (with mixed non-Python + binary + merge + Python commits)
    ext_source = tmp_path / "external_widget_lib"
    ext_source.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=str(ext_source), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Ext Dev"], cwd=str(ext_source), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "ext@example.com"], cwd=str(ext_source), check=True, capture_output=True)

    (ext_source / "README.md").write_text("# Widget\n", encoding="utf-8")
    c_ext_1 = git_commit(ext_source, "docs: initial readme", timestamp_iso="2025-02-01T09:00:00Z")
    (ext_source / "widget.py").write_text("def render(v):\n    return str(v)\n", encoding="utf-8")
    git_commit(ext_source, "feat: add python helper", timestamp_iso="2025-02-02T10:00:00Z")
    (ext_source / "app.ts").write_text("console.log('ready');\n", encoding="utf-8")
    c_ext_latest = git_commit(ext_source, "fix: patch frontend hook", timestamp_iso="2025-02-03T11:00:00Z")

    test_settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=storage_dir,
        allow_local_test_repos=True,
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as client:
        # Rejection of invalid/private URLs even via HTTP API
        r_bad_url = client.post(
            "/api/v1/repositories",
            json={"repository_url": "https://127.0.0.1/evil/repo"},
        )
        assert r_bad_url.status_code == 400
        assert r_bad_url.json()["error"]["code"] == "invalid_repository_url"

        # Baseline fastapi cannot be overwritten or re-indexed
        assert (
            client.post("/api/v1/repositories/fastapi/index").status_code == 400
        )

        # Onboard separate test repository via POST /api/v1/repositories
        r_create = client.post(
            "/api/v1/repositories",
            json={
                "repository_url": str(ext_source),
                "display_name": "External Widget Lib",
            },
        )
        assert r_create.status_code == 202
        created = r_create.json()
        new_repo_id = created["repository"]["repository_id"]
        assert new_repo_id == "local-external_widget_lib"

        # Duplicate onboarding returns 409
        r_dup = client.post(
            "/api/v1/repositories",
            json={"repository_url": str(ext_source)},
        )
        assert r_dup.status_code == 409
        assert r_dup.json()["error"]["code"] == "duplicate_repository"

        # Wait deterministically for background clone + indexing worker
        wait_for_onboarding_job(new_repo_id, timeout=30.0)

        # Status transitions to ready
        r_st = client.get(f"/api/v1/repositories/{new_repo_id}/status")
        assert r_st.status_code == 200
        st_body = r_st.json()
        assert st_body["indexing_status"] == "ready"
        assert st_body["commits_count"] == 3
        assert st_body["features_indexed"] is True
        assert st_body["domain_warning"] is not None

        # Repository appears in GET /api/v1/repositories alongside baseline fastapi
        r_list = client.get("/api/v1/repositories")
        assert r_list.status_code == 200
        repo_ids = {r["repository_id"] for r in r_list.json()["repositories"]}
        assert repo_ids == {"fastapi", new_repo_id}

        # Commits list loads for onboarded repository
        r_commits = client.get(f"/api/v1/repositories/{new_repo_id}/commits")
        assert r_commits.status_code == 200
        assert r_commits.json()["total_commits"] == 3

        # Predict & analyze non-Python commit c_ext_1 + latest commit c_ext_latest
        r_pred_nonpy = client.post(
            "/api/v1/predict",
            json={"repository_id": new_repo_id, "commit_sha": c_ext_1},
        )
        assert r_pred_nonpy.status_code == 200
        p_nonpy = r_pred_nonpy.json()
        assert p_nonpy["repository_id"] == new_repo_id
        assert p_nonpy["feature_count_used"] == 68
        assert p_nonpy["is_external_repository"] is True
        assert p_nonpy["model_domain_status"] == "experimental_cross_repository"
        assert "experimental" in p_nonpy["domain_warning"].lower()
        assert "0 analyzed pre-commit python files" in p_nonpy["feature_availability_note"].lower()

        r_anl = client.post(
            "/api/v1/analyze",
            json={"repository_id": new_repo_id, "commit_sha": c_ext_latest},
        )
        assert r_anl.status_code == 200
        anl_body = r_anl.json()
        assert anl_body["prediction"]["is_external_repository"] is True
        assert anl_body["file_risk_model_supported"] is False
        assert anl_body["explanation_available"] is True

        # SHAP explanation works on onboarded external repository without needing SZZ labels
        r_shap = client.get(
            f"/api/v1/explanations/{c_ext_latest}",
            params={"repo_id": new_repo_id},
        )
        assert r_shap.status_code == 200
        shap_body = r_shap.json()
        assert shap_body["repository_id"] == new_repo_id
        assert shap_body["additivity_check"]["passed"] is True
        assert shap_body["is_external_repository"] is True

        # History records isolate repository identity cleanly
        r_hist_ext = client.get("/api/v1/history", params={"repository_id": new_repo_id})
        assert r_hist_ext.status_code == 200
        assert r_hist_ext.json()["total_count"] == 2
        assert all(
            rec["repository_id"] == new_repo_id and rec["is_external_repository"] is True
            for rec in r_hist_ext.json()["records"]
        )
        r_hist_fast = client.get("/api/v1/history", params={"repository_id": "fastapi"})
        assert r_hist_fast.status_code == 200
        assert r_hist_fast.json()["total_count"] == 0

        # Concurrent indexing request rejected while job active
        with REGISTRY_LOCK:
            ACTIVE_JOBS.add(new_repo_id)
        try:
            r_conc = client.post(f"/api/v1/repositories/{new_repo_id}/index")
            assert r_conc.status_code == 409
            assert r_conc.json()["error"]["code"] == "indexing_in_progress"
        finally:
            with REGISTRY_LOCK:
                ACTIVE_JOBS.discard(new_repo_id)

        # Verify original baseline fastapi commits.jsonl is completely untouched
        assert fastapi_commits_path.read_bytes() == fastapi_commits_before

        # Verify production mode (allow_local_test_repos=False) blocks local paths via API
        prod_settings = Settings(
            data_dir=data_dir,
            artifacts_dir=tmp_path / "artifacts",
            storage_dir=storage_dir,
            allow_local_test_repos=False,
        )
        app.dependency_overrides[get_settings] = lambda: prod_settings
        r_local_blocked = client.post(
            "/api/v1/repositories",
            json={"repository_url": str(ext_source)},
        )
        assert r_local_blocked.status_code == 400

    _clear_caches()
    clear_repository_index_caches()
    clear_explanation_caches()


def _init_git_repo_with_commit(repo_dir: Path, filename: str = "app.py", content: str = "x = 1\n") -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test Dev"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo_dir), check=True, capture_output=True)
    (repo_dir / filename).write_text(content, encoding="utf-8")
    return git_commit(repo_dir, "feat: initial commit", timestamp_iso="2025-03-01T10:00:00Z")


def test_safe_remove_managed_dir_protects_unrelated_and_parent_directories(tmp_path: Path) -> None:
    managed_root = tmp_path / "repositories" / "demo-repo"
    managed_root.mkdir(parents=True)
    sibling_unrelated = tmp_path / "repositories" / "other-repo"
    sibling_unrelated.mkdir(parents=True)
    sibling_marker = sibling_unrelated / "keep.txt"
    sibling_marker.write_text("do not delete", encoding="utf-8")

    # 1. Refuses removing allowed_parent itself or parent directories
    with pytest.raises(GitExtractionError, match="outside managed parent"):
        safe_remove_managed_dir(managed_root, allowed_parent=managed_root)
    with pytest.raises(GitExtractionError, match="outside managed parent"):
        safe_remove_managed_dir(tmp_path / "repositories", allowed_parent=managed_root)

    # 2. Refuses deleting an unrelated sibling outside allowed_parent
    with pytest.raises(GitExtractionError, match="outside managed parent"):
        safe_remove_managed_dir(sibling_unrelated, allowed_parent=managed_root)
    assert sibling_marker.exists()

    # 3. Refuses symlink targets without deleting target contents
    symlink_target = tmp_path / "external_keep"
    symlink_target.mkdir()
    (symlink_target / "important.txt").write_text("safe", encoding="utf-8")
    link_path = managed_root / "repo"
    try:
        link_path.symlink_to(symlink_target, target_is_directory=True)
    except OSError:
        # Windows without Developer Mode may forbid directory symlinks; skip symlink sub-check cleanly
        pass
    else:
        with pytest.raises(GitExtractionError, match="symlink"):
            safe_remove_managed_dir(link_path, allowed_parent=managed_root)
        assert (symlink_target / "important.txt").exists()
        link_path.unlink()

    # 4. Successfully removes a managed subdir even with read-only files (Windows NTFS git pack files)
    clone_dir = managed_root / "repo"
    pack_dir = clone_dir / ".git" / "objects" / "pack"
    pack_dir.mkdir(parents=True)
    ro_pack = pack_dir / "pack-test.pack"
    ro_pack.write_bytes(b"PACKDATA")
    os.chmod(ro_pack, stat.S_IREAD)
    os.chmod(pack_dir, stat.S_IREAD | stat.S_IEXEC)

    safe_remove_managed_dir(clone_dir, allowed_parent=managed_root)
    assert not clone_dir.exists()
    assert sibling_marker.exists()


def test_update_or_clone_repository_safely_covers_first_clone_incremental_update_and_corrupt_recovery(
    tmp_path: Path,
) -> None:
    src_repo = tmp_path / "source_repo"
    c1 = _init_git_repo_with_commit(src_repo, "main.py", "def a(): return 1\n")

    managed_root = tmp_path / "repositories" / "demo-repo"
    managed_root.mkdir(parents=True)
    target_clone = managed_root / "repo"
    unrelated_meta = managed_root / "metadata.json"
    unrelated_meta.write_text('{"keep": true}', encoding="utf-8")

    # 1. First-time clone into non-existent target_clone
    update_or_clone_repository_safely(
        str(src_repo),
        target_clone,
        allow_local_path=True,
        allowed_parent=managed_root,
    )
    assert is_valid_git_repo(target_clone)
    head_1 = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(target_clone), check=True, capture_output=True, text=True
    ).stdout.strip()
    assert head_1 == c1

    # 2. Incremental re-index: new commit upstream is fetched cleanly into existing clone
    (src_repo / "main.py").write_text("def a(): return 2\n", encoding="utf-8")
    c2 = git_commit(src_repo, "fix: update return value", timestamp_iso="2025-03-02T10:00:00Z")
    marker = target_clone / ".git" / "local_reuse_marker"
    marker.write_text("reused", encoding="utf-8")

    update_or_clone_repository_safely(
        str(src_repo),
        target_clone,
        allow_local_path=True,
        allowed_parent=managed_root,
    )
    assert marker.exists()
    head_2 = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(target_clone), check=True, capture_output=True, text=True
    ).stdout.strip()
    assert head_2 == c2

    # 3. Corrupt / incomplete clone recovery WITH Windows read-only .git/objects/pack file
    safe_remove_managed_dir(target_clone, allowed_parent=managed_root)
    pack_dir = target_clone / ".git" / "objects" / "pack"
    pack_dir.mkdir(parents=True)
    ro_file = pack_dir / "pack-incomplete.idx"
    ro_file.write_bytes(b"corrupt")
    os.chmod(ro_file, stat.S_IREAD)
    (target_clone / "partial.txt").write_text("leftover", encoding="utf-8")
    assert not is_valid_git_repo(target_clone)

    # Re-running update_or_clone_repository_safely must clean up safely and clone cleanly without manual deletion
    update_or_clone_repository_safely(
        str(src_repo),
        target_clone,
        allow_local_path=True,
        allowed_parent=managed_root,
    )
    assert is_valid_git_repo(target_clone)
    assert not (target_clone / "partial.txt").exists()
    assert unrelated_meta.exists()


def test_reindex_existing_clone_failure_retry_and_concurrent_locking(tmp_path: Path) -> None:
    src_repo = tmp_path / "retry_source"
    c1 = _init_git_repo_with_commit(src_repo, "service.py", "def run(): return 1\n")

    data_dir = tmp_path / "data"
    storage_dir = tmp_path / "storage"
    (data_dir / "processed" / "fastapi" / "features").mkdir(parents=True, exist_ok=True)
    settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=storage_dir,
        allow_local_test_repos=True,
    )

    # 1. Initial onboarding succeeds (first-time clone)
    onboard_res = onboard_repository(
        repository_url=str(src_repo),
        settings=settings,
        display_name="Retry Widget",
        run_async=False,
    )
    repo_id = onboard_res["repository"]["repository_id"]
    assert onboard_res["status"]["indexing_status"] == "ready"
    assert onboard_res["status"]["commits_count"] == 1

    # 2. Re-indexing an existing valid clone fetches newly added commits
    (src_repo / "service.py").write_text("def run(): return 2\n", encoding="utf-8")
    c2 = git_commit(src_repo, "fix: increment output", timestamp_iso="2025-03-05T12:00:00Z")

    reindexed = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert reindexed["indexing_status"] == "ready"
    assert reindexed["commits_count"] == 2

    # Verify extracted commit log includes both c1 and c2
    commits_jsonl = settings.repositories_dir / repo_id / "commits.jsonl"
    extracted_shas = [json.loads(line)["commit_sha"] for line in commits_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert c1 in extracted_shas
    assert c2 in extracted_shas

    # 3. Simulated failed clone attempt leaving non-empty broken directory, followed by retry without manual cleanup
    repo_clone_dir = settings.repositories_dir / repo_id / "repo"
    backup_src = tmp_path / "retry_source_backup"
    src_repo.rename(backup_src)
    safe_remove_managed_dir(repo_clone_dir, allowed_parent=settings.repositories_dir / repo_id)
    (repo_clone_dir / ".git" / "objects" / "pack").mkdir(parents=True)
    broken_pack = repo_clone_dir / ".git" / "objects" / "pack" / "pack-stale.pack"
    broken_pack.write_bytes(b"stale")
    os.chmod(broken_pack, stat.S_IREAD)

    failed_status = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert failed_status["indexing_status"] == "failed"
    assert failed_status["error_message"]
    registry_status = RepositoryRegistry(settings.repositories_dir).get_entry(repo_id)
    assert registry_status is not None
    assert registry_status["indexing_status"] == "failed"

    # Restore valid source repository and retry re-index directly (no manual folder deletion!)
    backup_src.rename(src_repo)
    (src_repo / "service.py").write_text("def run(): return 3\n", encoding="utf-8")
    c3 = git_commit(src_repo, "feat: third commit", timestamp_iso="2025-03-06T12:00:00Z")

    retried = trigger_reindex_repository(repo_id, settings, run_async=False)
    assert retried["indexing_status"] == "ready"
    assert retried["commits_count"] == 3
    retried_shas = [json.loads(line)["commit_sha"] for line in commits_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert c3 in retried_shas

    # 4. Concurrent indexing requests for the same repo serialize cleanly or reject active duplicates with 409
    with REGISTRY_LOCK:
        ACTIVE_JOBS.add(repo_id)
    try:
        with pytest.raises(AppError) as conc_exc:
            trigger_reindex_repository(repo_id, settings, run_async=False)
        assert conc_exc.value.status_code == 409
        assert conc_exc.value.code == "indexing_in_progress"
    finally:
        with REGISTRY_LOCK:
            ACTIVE_JOBS.discard(repo_id)

    # Also verify simultaneous async submissions + per-repo update_or_clone serialization never collide
    results: list[str] = []
    barrier = threading.Barrier(2)

    def _submit() -> None:
        barrier.wait(timeout=5.0)
        try:
            trigger_reindex_repository(repo_id, settings, run_async=True)
            results.append("accepted")
        except AppError as exc:
            results.append(exc.code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_submit)
        f2 = pool.submit(_submit)
        f1.result(timeout=15.0)
        f2.result(timeout=15.0)

    wait_for_onboarding_job(repo_id, timeout=30.0)
    final_status = RepositoryRegistry(settings.repositories_dir).get_entry(repo_id)
    assert final_status is not None
    assert final_status["indexing_status"] == "ready"
    assert "accepted" in results
    assert all(code in {"accepted", "indexing_in_progress"} for code in results)

