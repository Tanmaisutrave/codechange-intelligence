"""FastAPI endpoints for opt-in experimental multi-language defect prediction."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.api_protection import INFERENCE_SCOPE, enforce_rate_limit, require_api_key
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.experimental import (
    ExperimentalModelListResponse,
    ExperimentalPredictRequest,
    ExperimentalPredictResponse,
)
from app.services.experimental_prediction_service import (
    list_experimental_models,
    predict_experimental_commit,
)

router = APIRouter(prefix="/experimental", tags=["experimental"])


@router.get(
    "/models",
    response_model=ExperimentalModelListResponse,
    summary="List registered opt-in experimental multi-language models and parser status",
)
def get_experimental_models(
    settings: Settings = Depends(get_settings),
) -> ExperimentalModelListResponse:
    data = list_experimental_models(settings)
    return ExperimentalModelListResponse(**data)


@router.post(
    "/predict",
    response_model=ExperimentalPredictResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Run opt-in experimental multi-language prediction for a single commit",
    dependencies=[
        Depends(require_api_key),
        Depends(enforce_rate_limit(INFERENCE_SCOPE)),
    ],
)
def post_experimental_predict(
    payload: ExperimentalPredictRequest,
    settings: Settings = Depends(get_settings),
) -> ExperimentalPredictResponse:
    result = predict_experimental_commit(
        repository_id=payload.repository_id,
        commit_sha=payload.commit_sha,
        experimental_model_id=payload.experimental_model_id,
        feature_schema_version=payload.feature_schema_version,
        settings=settings,
    )
    return ExperimentalPredictResponse(**result)
