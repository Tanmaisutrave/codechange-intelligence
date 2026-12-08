"""FastAPI endpoints for listing backend-indexed repositories and commits."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.prediction import RepositoryCommitsResponse, RepositoryListResponse
from app.services.repository_index_service import (
    list_indexed_repositories,
    list_repository_commits,
)

router = APIRouter(tags=["repositories"])


@router.get(
    "/repositories",
    response_model=RepositoryListResponse,
    summary="List repositories indexed on backend",
)
def get_repositories(
    settings: Settings = Depends(get_settings),
) -> RepositoryListResponse:
    repos = list_indexed_repositories(settings)
    return RepositoryListResponse(repositories=repos, total_count=len(repos))


@router.get(
    "/repositories/{repo_id}/commits",
    response_model=RepositoryCommitsResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="List commits from an indexed repository",
)
def get_repository_commits(
    repo_id: str,
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings),
) -> RepositoryCommitsResponse:
    total, items = list_repository_commits(
        repo_id,
        settings=settings,
        search=search,
        limit=limit,
        offset=offset,
    )
    return RepositoryCommitsResponse(
        repository_id=repo_id,
        total_commits=total,
        returned_count=len(items),
        commits=items,
    )
