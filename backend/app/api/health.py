from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from app.core.config import Settings, get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service liveness and configuration readiness."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        model_loaded=False,
        timestamp_utc=datetime.now(timezone.utc),
    )


@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    summary="Versioned service and model readiness check",
)
def get_v1_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return liveness plus live trained model availability for frontend integration."""
    model_ready = (
        settings.artifacts_dir / "models" / "selected_model_pipeline.joblib"
    ).exists()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        model_loaded=model_ready,
        timestamp_utc=datetime.now(timezone.utc),
    )
