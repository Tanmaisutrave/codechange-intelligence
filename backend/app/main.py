from fastapi import FastAPI
from app.api.explanations import router as explanations_router
from app.api.health import router as health_router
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
            "SZZ defect labeling, and future ML defect-risk prediction."
        ),
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(status_router, prefix=settings.api_v1_prefix)
    app.include_router(explanations_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
