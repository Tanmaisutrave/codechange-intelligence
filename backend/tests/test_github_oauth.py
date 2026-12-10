from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sqlite3
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.auth_sessions import SQLiteSessionStore
from app.core.config import Settings, get_settings
from app.main import create_app


def _oauth_settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=tmp_path / "storage",
        github_oauth_client_id="test-client",
        github_oauth_client_secret="test-secret",
        github_oauth_callback_url="http://127.0.0.1:8000/api/v1/auth/github/callback",
        frontend_url="http://localhost:5173",
        auth_session_ttl_seconds=3600,
        auth_cookie_secure=False,
    )


def _client(tmp_path):
    settings = _oauth_settings(tmp_path)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, follow_redirects=False), settings


def test_login_generates_state_and_secure_http_only_cookie(tmp_path):
    client, settings = _client(tmp_path)
    response = client.get("/api/v1/auth/github/login")
    assert response.status_code == 302
    assert "github.com/login/oauth/authorize" in response.headers["location"]
    assert "state=" in response.headers["location"]
    state_cookie = client.cookies.get(settings.auth_state_cookie_name)
    assert state_cookie
    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie


def test_callback_rejects_invalid_state(tmp_path):
    client, _ = _client(tmp_path)
    login = client.get("/api/v1/auth/github/login")
    assert login.status_code == 302
    response = client.get(
        "/api/v1/auth/github/callback",
        params={"code": "test-code", "state": "wrong-state"},
    )
    assert response.status_code == 302
    assert "invalid_oauth_state" in response.headers["location"]


def test_callback_success_creates_session_cookie_and_profile(monkeypatch, tmp_path):
    client, settings = _client(tmp_path)
    login = client.get("/api/v1/auth/github/login")
    state = client.cookies.get(settings.auth_state_cookie_name)

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"access_token": "mock-access-token"},
            )

        async def get(self, *args, **kwargs):
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "id": 123,
                    "login": "octocat",
                    "name": "The Octocat",
                    "avatar_url": "https://avatars.example/octocat.png",
                    "html_url": "https://github.com/octocat",
                    "bio": "Test profile",
                },
            )

    monkeypatch.setattr("app.api.auth.httpx.AsyncClient", MockAsyncClient)
    response = client.get(
        "/api/v1/auth/github/callback",
        params={"code": "test-code", "state": state},
    )
    assert response.status_code == 302
    assert response.headers["location"].endswith("/app")
    assert client.cookies.get(settings.auth_session_cookie_name)
    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    me = client.get("/api/v1/auth/github/me")
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["user"]["login"] == "octocat"


def test_failed_callback_redirects_with_error(tmp_path):
    client, _ = _client(tmp_path)
    response = client.get(
        "/api/v1/auth/github/callback",
        params={"error": "access_denied", "error_description": "denied"},
    )
    assert response.status_code == 302
    assert "github_authorization_denied" in response.headers["location"]


def test_logout_clears_session(tmp_path):
    client, settings = _client(tmp_path)
    store = SQLiteSessionStore(
        settings.storage_dir / "auth_sessions.sqlite3",
        3600,
    )
    session_id, _ = store.create({"login": "octocat"})
    client.cookies.set(settings.auth_session_cookie_name, session_id)

    response = client.post("/api/v1/auth/github/logout")
    assert response.status_code == 200
    assert response.json()["authenticated"] is False
    assert store.get(session_id) is None
    me = client.get("/api/v1/auth/github/me")
    assert me.status_code == 401


def test_session_expiration(tmp_path):
    store = SQLiteSessionStore(tmp_path / "session.sqlite3", ttl_seconds=300)
    session_id, expires = store.create({"login": "octocat"})
    assert store.get(session_id) is not None
    assert expires > datetime.now(timezone.utc)

    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    with sqlite3.connect(store.database_path) as connection:
        connection.execute(
            "UPDATE auth_sessions SET expires_at = ? WHERE session_id = ?",
            (past, session_id),
        )
    assert store.get(session_id) is None
