from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.explanations import router as explanations_router
from app.api.health import router as health_router
from app.api.prediction import router as prediction_router
from app.api.repositories import router as repositories_router
from app.api.status import router as status_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers


def create_app() -> FastAPI:
    """Create and configure the CodeChange Intelligence FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend API for CodeChange Intelligence — Git data acquisition, "
            "SZZ defect labeling, ML defect-risk prediction, and SHAP explainability."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(status_router, prefix=settings.api_v1_prefix)
    app.include_router(repositories_router, prefix=settings.api_v1_prefix)
    app.include_router(prediction_router, prefix=settings.api_v1_prefix)
    app.include_router(explanations_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
