"""FastAPI router for local commit-level SHAP explanations."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.api_protection import INFERENCE_SCOPE, enforce_rate_limit, require_api_key
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.explanations import CommitExplanationResponse
from app.services.explanation_service import get_commit_explanation

router = APIRouter(tags=["explanations"])


@router.get(
    "/explanations/{commit_sha}",
    response_model=CommitExplanationResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Get local SHAP explanation for a commit SHA",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(INFERENCE_SCOPE)),
    ],
)
def explain_commit(
    commit_sha: str,
    repo_id: str = Query(default="fastapi", min_length=1, max_length=64),
    settings: Settings = Depends(get_settings),
) -> CommitExplanationResponse:
    """Compute and return local positive-class SHAP contributions for a commit."""
    payload = get_commit_explanation(
        commit_sha,
        settings=settings,
        repo_id=repo_id,
    )
    return CommitExplanationResponse(**payload)
