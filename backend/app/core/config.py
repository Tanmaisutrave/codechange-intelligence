from functools import lru_cache
from pathlib import Path
from typing import Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.security import parse_cors_origins


BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_name: str = "CodeChange Intelligence API"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    github_token: str | None = None
    data_dir: Path = BACKEND_ROOT / "data"
    artifacts_dir: Path = BACKEND_ROOT / "artifacts"
    storage_dir: Path = BACKEND_ROOT / "storage"
    observation_window_days: int = 180
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    max_request_body_bytes: int = 1_048_576
    git_command_timeout_seconds: int = 60
    git_clone_timeout_seconds: int = 180
    clone_depth: int = 2000
    max_indexed_commits: int = 2000
    allowed_git_hosts: list[str] = ["github.com"]
    allow_local_test_repos: bool = False
    log_level: str = "INFO"

    # API protection (H1): optional static API key + per-client rate limits.
    # API_KEY unset/empty disables authentication (local development default).
    api_key: str | None = None
    rate_limit_per_minute: int = 30
    onboarding_rate_limit_per_minute: int = 10

    # GitHub OAuth (server-side authorization code flow).
    github_oauth_client_id: str | None = None
    github_oauth_client_secret: str | None = None
    github_oauth_callback_url: str = (
        "http://127.0.0.1:8000/api/v1/auth/github/callback"
    )
    frontend_url: str = "http://localhost:5173"
    auth_session_ttl_seconds: int = 604800
    auth_session_cookie_name: str = "cc_session"
    auth_state_cookie_name: str = "cc_oauth_state"
    auth_cookie_secure: bool = False

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _validate_cors_origins(cls, value: Any) -> list[str]:
        return parse_cors_origins(value)

    @property
    def raw_data_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def repositories_dir(self) -> Path:
        return self.data_dir / "repositories"

    @property
    def processed_data_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def manifests_dir(self) -> Path:
        return self.data_dir / "manifests"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
