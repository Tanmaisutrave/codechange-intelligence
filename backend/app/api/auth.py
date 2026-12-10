from __future__ import annotations

import hmac
import secrets
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.core.auth_sessions import SQLiteSessionStore
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError


router = APIRouter(prefix="/auth/github", tags=["authentication"])


def _session_store(settings: Settings) -> SQLiteSessionStore:
    return SQLiteSessionStore(
        settings.storage_dir / "auth_sessions.sqlite3",
        settings.auth_session_ttl_seconds,
    )


def _oauth_configured(settings: Settings) -> bool:
    return bool(
        (settings.github_oauth_client_id or "").strip()
        and (settings.github_oauth_client_secret or "").strip()
    )


def _frontend_login_url(settings: Settings, *, error: str | None = None) -> str:
    base = settings.frontend_url.rstrip("/")
    if error:
        return f"{base}/login?error={error}"
    return f"{base}/login"


@router.get("/login")
async def github_login(settings: Settings = Depends(get_settings)) -> RedirectResponse:
    if not _oauth_configured(settings):
        raise AppError(
            code="github_oauth_not_configured",
            message="GitHub OAuth is not configured on the backend.",
            status_code=503,
        )

    state = secrets.token_urlsafe(32)
    query = urlencode(
        {
            "client_id": settings.github_oauth_client_id,
            "redirect_uri": settings.github_oauth_callback_url,
            "scope": "read:user",
            "state": state,
        }
    )
    response = RedirectResponse(
        url=f"https://github.com/login/oauth/authorize?{query}",
        status_code=302,
    )
    response.set_cookie(
        settings.auth_state_cookie_name,
        state,
        max_age=600,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/api/v1/auth/github",
    )
    return response


@router.get("/callback")
async def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    if error:
        safe_error = "github_authorization_denied" if error == "access_denied" else "github_oauth_failed"
        response = RedirectResponse(
            url=_frontend_login_url(settings, error=safe_error),
            status_code=302,
        )
        response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
        return response

    expected_state = request.cookies.get(settings.auth_state_cookie_name)
    if (
        not code
        or not state
        or not expected_state
        or not hmac.compare_digest(state, expected_state)
    ):
        response = RedirectResponse(
            url=_frontend_login_url(settings, error="invalid_oauth_state"),
            status_code=302,
        )
        response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
        return response

    if not _oauth_configured(settings):
        raise AppError(
            code="github_oauth_not_configured",
            message="GitHub OAuth is not configured on the backend.",
            status_code=503,
        )

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.github_oauth_client_id,
                "client_secret": settings.github_oauth_client_secret,
                "code": code,
                "redirect_uri": settings.github_oauth_callback_url,
            },
        )
        token_payload = token_response.json()
        access_token = token_payload.get("access_token")
        if token_response.status_code != 200 or not access_token:
            response = RedirectResponse(
                url=_frontend_login_url(settings, error="github_token_exchange_failed"),
                status_code=302,
            )
            response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
            return response

        profile_response = await client.get(
            "https://api.github.com/user",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        if profile_response.status_code != 200:
            response = RedirectResponse(
                url=_frontend_login_url(settings, error="github_profile_failed"),
                status_code=302,
            )
            response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
            return response
        github_profile = profile_response.json()

    profile = {
        "id": github_profile.get("id"),
        "login": github_profile.get("login"),
        "name": github_profile.get("name"),
        "avatar_url": github_profile.get("avatar_url"),
        "html_url": github_profile.get("html_url"),
        "bio": github_profile.get("bio"),
    }
    store = _session_store(settings)
    session_id, expires = store.create(profile)
    response = RedirectResponse(url=f"{settings.frontend_url.rstrip('/')}/app", status_code=302)
    response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
    response.set_cookie(
        settings.auth_session_cookie_name,
        session_id,
        expires=expires,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/me")
async def github_me(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    session_id = request.cookies.get(settings.auth_session_cookie_name)
    profile = _session_store(settings).get(session_id)
    if profile is None:
        return JSONResponse(
            status_code=401,
            content={
                "authenticated": False,
                "user": None,
                "error": {"code": "invalid_or_expired_session", "message": "Your session is invalid or has expired."},
            },
        )
    return JSONResponse(
        content={"authenticated": True, "user": profile, "error": None}
    )


@router.post("/logout")
async def github_logout(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    session_id = request.cookies.get(settings.auth_session_cookie_name)
    _session_store(settings).delete(session_id)
    response = JSONResponse(
        content={"authenticated": False, "message": "Signed out successfully."}
    )
    response.delete_cookie(settings.auth_session_cookie_name, path="/")
    response.delete_cookie(settings.auth_state_cookie_name, path="/api/v1/auth/github")
    return response
