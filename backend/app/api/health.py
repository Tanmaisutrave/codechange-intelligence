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
