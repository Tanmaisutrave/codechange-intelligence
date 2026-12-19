"""FastAPI routers for defect prediction, commit analysis, history, and metrics."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query

from app.core.api_protection import INFERENCE_SCOPE, enforce_rate_limit, require_api_key
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.prediction import (
    AnalyzeRequest,
    AnalyzeResponse,
    CrossLanguageEvaluationResponse,
    CrossRepoEvaluationResponse,
    HistoryListResponse,
    MetricsOverviewResponse,
    PredictionResponse,
    PredictRequest,
)
from app.services.metrics_service import (
    get_cross_language_evaluation_overview,
    get_cross_repo_evaluation_overview,
    get_model_metrics_overview,
)
from app.services.prediction_service import (
    analyze_repository_commit,
    list_analysis_history,
    predict_commit_risk,
)

router = APIRouter(tags=["prediction"])


@router.post(
    "/predict",
    response_model=PredictionResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Predict commit-level defect risk probability",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(INFERENCE_SCOPE)),
    ],
)
def post_predict(
    payload: PredictRequest,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key", max_length=64),
    settings: Settings = Depends(get_settings),
) -> PredictionResponse:
    prediction, _commit = predict_commit_risk(
        repository_id=payload.repository_id,
        commit_sha=payload.commit_sha,
        settings=settings,
        record_history=payload.record_history,
        analysis_source="predict",
        idempotency_key=payload.idempotency_key or x_idempotency_key,
    )
    return PredictionResponse(**prediction)


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Analyze repository commit risk with changed-file context and explanation metadata",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(INFERENCE_SCOPE)),
    ],
)
def post_analyze(
    payload: AnalyzeRequest,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key", max_length=64),
    settings: Settings = Depends(get_settings),
) -> AnalyzeResponse:
    result = analyze_repository_commit(
        repository_id=payload.repository_id,
        commit_sha=payload.commit_sha,
        settings=settings,
        idempotency_key=payload.idempotency_key or x_idempotency_key,
    )
    return AnalyzeResponse(**result)


@router.get(
    "/history",
    response_model=HistoryListResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Search, filter, sort, paginate, and summarize persisted commit analysis history",
)
def get_history(
    repository_id: str | None = Query(default=None, max_length=64),
    search: str | None = Query(default=None, max_length=120),
    risk_tier: str | None = Query(default=None, max_length=20),
    model_name: str | None = Query(default=None, max_length=80),
    analysis_source: str | None = Query(default=None, max_length=20),
    prediction_status: str | None = Query(default=None, max_length=20),
    date_from: str | None = Query(default=None, max_length=64),
    date_to: str | None = Query(default=None, max_length=64),
    sort_by: str = Query(default="analyzed_at_utc", max_length=32),
    sort_order: str = Query(default="desc", max_length=10),
    page: int | None = Query(default=None, ge=1),
    page_size: int | None = Query(default=None, ge=1, le=500),
    limit: int | None = Query(default=None, ge=1, le=500),
    offset: int | None = Query(default=None, ge=0),
    settings: Settings = Depends(get_settings),
) -> HistoryListResponse:
    data = list_analysis_history(
        settings=settings,
        repository_id=repository_id,
        search=search,
        risk_tier=risk_tier,
        model_name=model_name,
        analysis_source=analysis_source,
        prediction_status=prediction_status,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        limit=limit,
        offset=offset,
    )
    return HistoryListResponse(**data)


@router.get(
    "/metrics",
    response_model=MetricsOverviewResponse,
    responses={503: {"model": ErrorResponse}},
    summary="Get saved ML model evaluation metrics and global SHAP feature importance",
)
def get_metrics(
    settings: Settings = Depends(get_settings),
) -> MetricsOverviewResponse:
    data = get_model_metrics_overview(settings)
    return MetricsOverviewResponse(**data)


@router.get(
    "/metrics/cross-repository",
    response_model=CrossRepoEvaluationResponse,
    summary="Get Phase 8.11 cross-repository validation, LORO, calibration, domain shift, and SHAP stability diagnostics",
)
def get_cross_repository_metrics(
    settings: Settings = Depends(get_settings),
) -> CrossRepoEvaluationResponse:
    data = get_cross_repo_evaluation_overview(settings)
    return CrossRepoEvaluationResponse(**data)


@router.get(
    "/metrics/cross-language",
    response_model=CrossLanguageEvaluationResponse,
    summary="Get Phase 8.12 cross-language robustness, ablation, structural parser, and LORO metrics",
)
def get_cross_language_metrics(
    settings: Settings = Depends(get_settings),
) -> CrossLanguageEvaluationResponse:
    data = get_cross_language_evaluation_overview(settings)
    return CrossLanguageEvaluationResponse(**data)
