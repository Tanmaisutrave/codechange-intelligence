"""FastAPI endpoints for listing, onboarding, indexing, and inspecting repositories."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from app.core.api_protection import (
    ONBOARDING_SCOPE,
    enforce_rate_limit,
    require_api_key,
)
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.dependency_graph import RepositoryDependencyGraphResponse
from app.schemas.file_risk import FileRiskCategory, RepositoryFileRiskResponse
from app.schemas.prediction import (
    CreateRepositoryRequest,
    RepositoryCommitsResponse,
    RepositoryCreateResponse,
    RepositoryListResponse,
    RepositoryStatusResponse,
    RepositorySummaryItem,
)
from app.services.dependency_graph_service import get_repository_dependency_graph
from app.services.file_risk_service import get_repository_file_risks
from app.services.repository_index_service import (
    get_indexed_repository,
    list_indexed_repositories,
    list_repository_commits,
)
from app.services.repository_onboarding_service import (
    get_repository_status,
    onboard_repository,
    trigger_reindex_repository,
)

router = APIRouter(tags=["repositories"])


@router.get(
    "/repositories",
    response_model=RepositoryListResponse,
    summary="List baseline and onboarded repositories on backend",
)
def get_repositories(
    settings: Settings = Depends(get_settings),
) -> RepositoryListResponse:
    repos = list_indexed_repositories(settings)
    return RepositoryListResponse(repositories=repos, total_count=len(repos))


@router.post(
    "/repositories",
    response_model=RepositoryCreateResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Onboard a public GitHub HTTPS repository for background cloning and indexing",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(ONBOARDING_SCOPE)),
    ],
)
def create_repository(
    payload: CreateRepositoryRequest,
    settings: Settings = Depends(get_settings),
) -> RepositoryCreateResponse:
    result = onboard_repository(
        repository_url=payload.repository_url,
        settings=settings,
        display_name=payload.display_name,
        default_branch=payload.default_branch,
    )
    return RepositoryCreateResponse(**result)


@router.get(
    "/repositories/{repo_id}",
    response_model=RepositorySummaryItem,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Get summary metadata for a single repository",
)
def get_repository_detail(
    repo_id: str,
    settings: Settings = Depends(get_settings),
) -> RepositorySummaryItem:
    repo = get_indexed_repository(repo_id, settings)
    return RepositorySummaryItem(**repo)


@router.get(
    "/repositories/{repo_id}/status",
    response_model=RepositoryStatusResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Get repository cloning and indexing state-machine status",
)
def get_repository_indexing_status(
    repo_id: str,
    settings: Settings = Depends(get_settings),
) -> RepositoryStatusResponse:
    data = get_repository_status(repo_id, settings)
    return RepositoryStatusResponse(**data)


@router.post(
    "/repositories/{repo_id}/index",
    response_model=RepositoryStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Re-index an onboarded external repository in background",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(ONBOARDING_SCOPE)),
    ],
)
def reindex_repository(
    repo_id: str,
    settings: Settings = Depends(get_settings),
) -> RepositoryStatusResponse:
    data = trigger_reindex_repository(repo_id, settings)
    return RepositoryStatusResponse(**data)


@router.get(
    "/repositories/{repo_id}/commits",
    response_model=RepositoryCommitsResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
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


@router.get(
    "/repositories/{repo_id}/dependencies",
    response_model=RepositoryDependencyGraphResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Get persisted real file-to-file dependency graph for an indexed repository",
)
def get_repository_dependencies(
    repo_id: str,
    include_external: bool = Query(default=True),
    include_unresolved: bool = Query(default=True),
    limit_nodes: int = Query(default=500, ge=1, le=2000),
    limit_edges: int = Query(default=2000, ge=1, le=10000),
    settings: Settings = Depends(get_settings),
) -> RepositoryDependencyGraphResponse:
    data = get_repository_dependency_graph(
        repo_id,
        settings=settings,
        include_external=include_external,
        include_unresolved=include_unresolved,
        limit_nodes=limit_nodes,
        limit_edges=limit_edges,
    )
    return RepositoryDependencyGraphResponse(**data)


@router.get(
    "/repositories/{repo_id}/file-risks",
    response_model=RepositoryFileRiskResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Get classified file-level heuristic risk indicators for an indexed repository",
)
def get_repository_file_risk_classification(
    repo_id: str,
    risk_category: FileRiskCategory | None = Query(default=None),
    search: str | None = Query(default=None, max_length=160),
    language: str | None = Query(default=None, max_length=64),
    sort_by: Literal[
        "risk_score", "churn", "commit_count", "cyclomatic_complexity", "file_path"
    ] = Query(default="risk_score"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings),
) -> RepositoryFileRiskResponse:
    data = get_repository_file_risks(
        repo_id,
        settings=settings,
        risk_category=risk_category,
        search=search,
        language=language,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return RepositoryFileRiskResponse(**data)
