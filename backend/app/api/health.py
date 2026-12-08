from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.schemas.common import HealthResponse, ReadinessResponse
from app.services.prediction_service import _get_prediction_bundle
from storage.history_store import is_storage_writable

router = APIRouter(tags=["health"])

_REQUIRED_MODEL_FILES = (
    "selected_model_pipeline.joblib",
    "model_metadata.json",
    "feature_columns.json",
    "model_comparison.json",
    "confusion_matrices.json",
    "training_config.json",
)


def evaluate_readiness(settings: Settings) -> dict[str, object]:
    """Inspect model artifacts, loaded ML bundle, and writable persistent storage."""
    models_dir = settings.artifacts_dir / "models"
    artifacts_ok = all((models_dir / fname).exists() for fname in _REQUIRED_MODEL_FILES)

    model_loaded = False
    if artifacts_ok:
        try:
            _get_prediction_bundle(str(models_dir))
            model_loaded = True
        except (AppError, OSError, ValueError, KeyError):
            model_loaded = False

    storage_ok = is_storage_writable(settings.storage_dir)
    ready = artifacts_ok and model_loaded and storage_ok
    checks = {
        "app_alive": True,
        "model_artifacts_available": artifacts_ok,
        "model_loaded": model_loaded,
        "storage_available": storage_ok,
    }
    if ready:
        detail = "All required ML artifacts, loaded pipeline, and history storage are available."
    else:
        failing = [k for k, v in checks.items() if not v]
        detail = f"Service not ready; failed checks: {', '.join(failing)}."
    return {
        "ready": ready,
        "artifacts_ok": artifacts_ok,
        "model_loaded": model_loaded,
        "storage_ok": storage_ok,
        "checks": checks,
        "detail": detail,
    }


@router.get("/health", response_model=HealthResponse, summary="Service liveness check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return fast service liveness (preserved backwards-compatible Phase 8.2 schema)."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        app_alive=True,
        model_loaded=False,
        model_artifacts_available=False,
        storage_available=False,
        timestamp_utc=datetime.now(timezone.utc),
    )


@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    summary="Versioned service, model, and storage health status",
)
def get_v1_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return liveness plus live trained model, artifact, and storage diagnostics."""
    diag = evaluate_readiness(settings)
    return HealthResponse(
        status="ok" if diag["ready"] else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        app_alive=True,
        model_loaded=bool(diag["model_loaded"]),
        model_artifacts_available=bool(diag["artifacts_ok"]),
        storage_available=bool(diag["storage_ok"]),
        timestamp_utc=datetime.now(timezone.utc),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Production readiness probe (verifies model artifacts, model load, and storage)",
)
@router.get(
    "/api/v1/ready",
    response_model=ReadinessResponse,
    summary="Versioned production readiness probe",
)
def get_readiness(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ReadinessResponse:
    """Return HTTP 200 only when artifacts, model pipeline, and storage are verified ready."""
    diag = evaluate_readiness(settings)
    is_ready = bool(diag["ready"])
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        app_alive=True,
        model_artifacts_available=bool(diag["artifacts_ok"]),
        model_loaded=bool(diag["model_loaded"]),
        storage_available=bool(diag["storage_ok"]),
        checks=dict(diag["checks"]),  # type: ignore[arg-type]
        detail=str(diag["detail"]),
        timestamp_utc=datetime.now(timezone.utc),
    )
