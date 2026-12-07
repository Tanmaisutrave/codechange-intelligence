from fastapi.testclient import TestClient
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


def test_status_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "phase_8_2_data_pipeline"
    assert body["candidate_repositories_count"] == 3
    assert body["observation_window_days"] == 180
    assert body["ml_model_status"] == "not_trained"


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
