"""Phase 8.14 Stage 2 (H1) tests: API key auth + per-client rate limiting."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app

_VALID_SHA = "1234567890abcdef1234567890abcdef12345678"


def _override(app, settings: Settings) -> None:
    app.dependency_overrides[get_settings] = lambda: settings


def _tmp_settings(tmp_path: Path, **overrides) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=tmp_path / "storage",
        **overrides,
    )


def test_api_key_enforced_when_configured(tmp_path: Path) -> None:
    """With API_KEY set, expensive endpoints reject missing/invalid keys with 401."""
    app = create_app()
    _override(app, _tmp_settings(tmp_path, api_key="stage2-secret-key"))
    client = TestClient(app)

    # Missing key
    r_none = client.post(
        "/api/v1/predict",
        json={"repository_id": "fastapi", "commit_sha": _VALID_SHA},
        headers={"X-Real-IP": "10.20.0.1"},
    )
    assert r_none.status_code == 401
    body = r_none.json()
    assert body["error"]["code"] == "missing_or_invalid_api_key"

    # Wrong key
    r_bad = client.post(
        "/api/v1/predict",
        json={"repository_id": "fastapi", "commit_sha": _VALID_SHA},
        headers={"X-Real-IP": "10.20.0.2", "X-API-Key": "wrong-key"},
    )
    assert r_bad.status_code == 401
    assert r_bad.json()["error"]["code"] == "missing_or_invalid_api_key"

    # Correct key passes the auth gate (any non-401 outcome proves authorization).
    r_ok = client.post(
        "/api/v1/predict",
        json={"repository_id": "fastapi", "commit_sha": _VALID_SHA},
        headers={"X-Real-IP": "10.20.0.3", "X-API-Key": "stage2-secret-key"},
    )
    assert r_ok.status_code != 401

    # Protected GET endpoint (SHAP explanations) also requires the key.
    r_exp = client.get(
        "/api/v1/explanations/1234567890abcdef1234567890abcdef12345678",
        headers={"X-Real-IP": "10.20.0.4"},
    )
    assert r_exp.status_code == 401
    assert r_exp.json()["error"]["code"] == "missing_or_invalid_api_key"

    # Onboarding POST is likewise protected.
    r_onboard = client.post(
        "/api/v1/repositories",
        json={"repository_url": "https://github.com/octocat/Hello-World"},
        headers={"X-Real-IP": "10.20.0.5"},
    )
    assert r_onboard.status_code == 401


def test_api_key_disabled_by_default_allows_local_dev() -> None:
    """Without API_KEY (default), endpoints stay open for local development."""
    app = create_app()
    client = TestClient(app)
    r = client.post(
        "/api/v1/predict",
        json={"repository_id": "fastapi", "commit_sha": _VALID_SHA},
        headers={"X-Real-IP": "10.21.0.1"},
    )
    assert r.status_code != 401


def test_inference_rate_limit_returns_429_with_retry_after(tmp_path: Path) -> None:
    """Per-client inference limit trips to 429 and carries Retry-After."""
    app = create_app()
    _override(
        app,
        _tmp_settings(tmp_path, rate_limit_per_minute=3, onboarding_rate_limit_per_minute=100),
    )
    client = TestClient(app)
    headers = {"X-Real-IP": "10.22.0.7"}
    statuses = []
    for _ in range(5):
        r = client.post(
            "/api/v1/predict",
            json={"repository_id": "no-such-repo", "commit_sha": _VALID_SHA},
            headers=headers,
        )
        statuses.append(r.status_code)
    # First three hit the handler (non-429, e.g. 404 for unknown repo)...
    assert all(s != 429 for s in statuses[:3])
    # ...then the limiter trips with a structured 429.
    assert statuses[3] == 429
    assert statuses[4] == 429
    r429 = client.post(
        "/api/v1/predict",
        json={"repository_id": "no-such-repo", "commit_sha": _VALID_SHA},
        headers=headers,
    )
    assert r429.json()["error"]["code"] == "rate_limit_exceeded"
    assert "Retry-After" in r429.headers

    # A different client (distinct API key fingerprint) has its own budget.
    r_other = client.post(
        "/api/v1/predict",
        json={"repository_id": "no-such-repo", "commit_sha": _VALID_SHA},
        headers={"X-Real-IP": "10.22.0.7", "X-API-Key": "someone-else"},
    )
    assert r_other.status_code != 429


def test_onboarding_rate_limit_tighter_than_inference(tmp_path: Path) -> None:
    """Onboarding (clone+index jobs) enforces its own, lower per-client limit."""
    app = create_app()
    _override(
        app,
        _tmp_settings(
            tmp_path,
            rate_limit_per_minute=100,
            onboarding_rate_limit_per_minute=2,
            allow_local_test_repos=False,
        ),
    )
    client = TestClient(app)
    headers = {"X-Real-IP": "10.23.0.9"}
    statuses = [
        client.post(
            "/api/v1/repositories",
            json={"repository_url": "https://127.0.0.1/evil/repo"},
            headers=headers,
        ).status_code
        for _ in range(3)
    ]
    assert statuses[:2] == [400, 400]
    assert statuses[2] == 429


def test_rate_limit_disabled_with_zero(tmp_path: Path) -> None:
    """RATE_LIMIT_PER_MINUTE=0 disables the limiter entirely."""
    app = create_app()
    _override(app, _tmp_settings(tmp_path, rate_limit_per_minute=0, onboarding_rate_limit_per_minute=0))
    client = TestClient(app)
    headers = {"X-Real-IP": "10.24.0.3"}
    statuses = [
        client.post(
            "/api/v1/predict",
            json={"repository_id": "no-such-repo", "commit_sha": _VALID_SHA},
            headers=headers,
        ).status_code
        for _ in range(6)
    ]
    assert all(s != 429 for s in statuses)


def test_github_oauth_routes_removed_and_direct_access_preserved() -> None:
    """Removed GitHub OAuth endpoints return 404 while API endpoints stay directly usable."""
    app = create_app()
    client = TestClient(app)

    assert client.get("/api/v1/auth/github/login").status_code == 404
    assert client.get("/api/v1/auth/github/callback").status_code == 404
    assert client.get("/api/v1/auth/github/me").status_code == 404
    assert client.post("/api/v1/auth/github/logout").status_code == 404

    r_repos = client.get("/api/v1/repositories")
    assert r_repos.status_code == 200
    assert r_repos.headers.get("access-control-allow-credentials") is None
