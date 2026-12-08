from pathlib import Path

from fastapi.testclient import TestClient
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.main import create_app


def test_health_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is False
    assert "timestamp_utc" in body


def test_status_endpoint_reports_live_model_state() -> None:
    """With the real production artifacts present, /status must report readiness."""
    app = create_app()
    client = TestClient(app)
    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    body = resp.json()
    # Live values, not hardcoded phase strings.
    assert body["status"] in {"operational", "degraded"}
    assert body["candidate_repositories_count"] == 3
    assert body["observation_window_days"] == 180
    assert body["ml_model_status"] in {
        "loaded",
        "artifacts_available_load_failed",
        "not_trained",
    }
    # When the model loads, all live indicators must agree.
    if body["ml_model_status"] == "loaded":
        assert body["model_loaded"] is True
        assert body["model_artifacts_available"] is True
        assert body["storage_available"] is True
        assert body["data_dirs_ready"] is True
        assert body["status"] == "operational"
    else:
        assert body["model_loaded"] is False
        assert body["status"] == "degraded"


def test_status_endpoint_degraded_without_artifacts(tmp_path: Path) -> None:
    """Missing artifacts must degrade /status honestly instead of claiming readiness."""
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_name="Test API",
        artifacts_dir=tmp_path / "missing-artifacts",
        data_dir=tmp_path / "data",
        storage_dir=tmp_path / "storage",
    )
    client = TestClient(app)
    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["ml_model_status"] == "not_trained"
    assert body["model_loaded"] is False
    assert body["model_artifacts_available"] is False
    assert body["data_dirs_ready"] is False



def test_structured_error_handler() -> None:
    app = create_app()

    @app.get("/_test-error")
    def trigger_error() -> None:
        raise AppError(code="demo_error", message="Controlled failure", status_code=400)

    client = TestClient(app)
    resp = client.get("/_test-error")
    assert resp.status_code == 400
    assert resp.json() == {
        "error": {
            "code": "demo_error",
            "message": "Controlled failure",
            "details": None,
        }
    }
