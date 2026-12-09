from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.security import (
    parse_cors_origins,
    redact_sensitive_text,
    validate_git_ref_or_range,
    validate_git_remote_url,
)
from app.main import create_app
from ml.datasets.git_extractor import clone_or_update_repository, extract_commits
from ml.training.pipeline import run_training_pipeline
from storage.history_store import AnalysisHistoryStore
from tests.conftest import git_commit
from tests.test_ml_training import _make_synthetic_feature_records
from tests.test_prediction_api import _clear_caches


def test_security_url_ref_cors_and_token_redaction(tmp_path: Path) -> None:
    assert (
        validate_git_remote_url("https://github.com/fastapi/fastapi.git")
        == "https://github.com/fastapi/fastapi.git"
    )
    for bad_url in (
        "file:///etc/passwd",
        "ext::sh -c id",
        "http://github.com/fastapi/fastapi.git",
        "https://127.0.0.1/repo.git",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/internal.git",
        "https://user:secret@github.com/a/b.git",
        "-u./evil",
        "https://localhost/repo.git",
    ):
        with pytest.raises(ValueError):
            validate_git_remote_url(bad_url)

    with pytest.raises(Exception):
        clone_or_update_repository("ext::id", tmp_path / "dest", allow_local_path=False)

    assert validate_git_ref_or_range("main") == "main"
    for bad_ref in ("--upload-pack=evil", "-n", "a b", "main@{0}"):
        with pytest.raises(ValueError):
            validate_git_ref_or_range(bad_ref)

    with pytest.raises(ValueError):
        parse_cors_origins("*")
    assert parse_cors_origins("https://app.example.com,http://localhost:5173/") == [
        "https://app.example.com",
        "http://localhost:5173",
    ]

    redacted = redact_sensitive_text(
        "Failed auth with ghp_1234567890abcdef and Bearer secret.token.value"
    )
    assert "ghp_" not in redacted
    assert "secret.token.value" not in redacted


def test_path_traversal_payload_limit_readiness_and_security_headers(
    temp_git_repo: Path, tmp_path: Path
) -> None:
    _clear_caches()
    recs = _make_synthetic_feature_records(120, seed=11)
    src = temp_git_repo / "app.py"
    src.write_text("x = 1\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: init", timestamp_iso="2025-01-01T00:00:00Z")
    recs[0]["commit_sha"] = c1

    data_dir = tmp_path / "data"
    raw_repo = data_dir / "raw" / "synth"
    feat_dir = data_dir / "processed" / "synth" / "features"
    models_dir = tmp_path / "artifacts" / "models"
    storage_dir = tmp_path / "storage"
    raw_repo.mkdir(parents=True, exist_ok=True)
    feat_dir.mkdir(parents=True, exist_ok=True)

    extracted = extract_commits(temp_git_repo, repository_id="synth")
    (raw_repo / "commits.jsonl").write_text(
        "\n".join(json.dumps(asdict(c)) for c in extracted) + "\n",
        encoding="utf-8",
    )
    feat_path = feat_dir / "commit_features.jsonl"
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    run_training_pipeline(
        repo_id="synth",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=models_dir,
        random_state=42,
    )

    test_settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=storage_dir,
        max_request_body_bytes=512,
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app, raise_server_exceptions=False) as client:
        # 1) Readiness returns 200 when artifacts, loaded model, and storage are healthy
        r_ready = client.get("/ready")
        assert r_ready.status_code == 200
        body = r_ready.json()
        assert body["status"] == "ready"
        assert body["model_artifacts_available"] is True
        assert body["model_loaded"] is True
        assert body["storage_available"] is True
        assert r_ready.headers.get("x-content-type-options") == "nosniff"
        assert r_ready.headers.get("x-frame-options") == "DENY"

        r_v1_health = client.get("/api/v1/health")
        assert r_v1_health.status_code == 200
        assert r_v1_health.headers.get("cache-control") == "no-store"

        # 2) Path traversal rejection on repo_id across endpoints
        for traversal in ("../secret", "..", "a/b", r"a\b", "-flag"):
            r_pred = client.post(
                "/api/v1/predict",
                json={"repository_id": traversal, "commit_sha": c1},
            )
            assert r_pred.status_code == 400
            assert r_pred.json()["error"]["code"] == "invalid_repository_id"

            r_hist = client.get("/api/v1/history", params={"repository_id": traversal})
            assert r_hist.status_code == 400

            r_exp = client.get(f"/api/v1/explanations/{c1}", params={"repo_id": traversal})
            assert r_exp.status_code == 400

        # Direct invalid repo_id in path param -> 400; URL-normalized '..' -> 400 or 404
        for bad_path_id in ("-flag", "foo..bar", "a%5Cb"):
            r_repo = client.get(f"/api/v1/repositories/{bad_path_id}/commits")
            assert r_repo.status_code == 400
            assert r_repo.json()["error"]["code"] == "invalid_repository_id"
        for norm_id in ("..", "..%2Fsecret"):
            assert client.get(f"/api/v1/repositories/{norm_id}/commits").status_code in {400, 404}

        # 3) Request body size guard -> 413
        oversized = {"repository_id": "synth", "commit_sha": c1, "extra": "x" * 700}
        r_big = client.post("/api/v1/predict", json=oversized)
        assert r_big.status_code == 413
        assert r_big.json()["error"]["code"] == "payload_too_large"

        # 4) Unhandled internal error never leaks traceback or details
        @app.get("/_boom")
        def boom() -> None:
            raise RuntimeError("secret internal failure detail")

        r_500 = client.get("/_boom")
        assert r_500.status_code == 500
        assert r_500.json()["error"]["details"] is None
        assert "secret internal failure detail" not in r_500.text

        # 5) Missing artifacts -> /ready returns 503 not_ready and /api/v1/health reports degraded
        _clear_caches()
        broken_settings = Settings(
            data_dir=data_dir,
            artifacts_dir=tmp_path / "missing_artifacts",
            storage_dir=storage_dir,
        )
        app.dependency_overrides[get_settings] = lambda: broken_settings
        r_not_ready = client.get("/api/v1/ready")
        assert r_not_ready.status_code == 503
        assert r_not_ready.json()["status"] == "not_ready"
        assert r_not_ready.json()["model_artifacts_available"] is False
        assert r_not_ready.json()["model_loaded"] is False
        r_deg = client.get("/api/v1/health")
        assert r_deg.status_code == 200
        assert r_deg.json()["status"] == "degraded"
        assert r_deg.json()["model_loaded"] is False
        _clear_caches()


def test_history_store_concurrency_and_corrupt_line_resilience(tmp_path: Path) -> None:
    history_file = tmp_path / "storage" / "analysis_history.jsonl"
    store = AnalysisHistoryStore(history_file)

    def write_one(idx: int) -> None:
        store.append_record({"analysis_id": f"anl-{idx}", "repository_id": "fastapi"})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write_one, range(24)))

    # Inject a corrupted line and verify list_records gracefully skips it
    with history_file.open("a", encoding="utf-8") as fh:
        fh.write("{corrupt-json-line\n")

    rows, total = store.list_records(limit=100)
    assert len(rows) == 24
    assert total == 24
    assert {r["analysis_id"] for r in rows} == {f"anl-{i}" for i in range(24)}
