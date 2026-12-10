from contextlib import asynccontextmanager
import logging
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.explanations import router as explanations_router
from app.api.auth import router as auth_router
from app.api.experimental import router as experimental_router
from app.api.health import evaluate_readiness, router as health_router
from app.api.prediction import router as prediction_router
from app.api.repositories import router as repositories_router
from app.api.status import router as status_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.request_id import add_request_id_filter, request_id_middleware
from app.services.metrics_service import get_model_metrics_overview

logger = logging.getLogger("codechange.api")


def create_app() -> FastAPI:
    """Create and configure the CodeChange Intelligence FastAPI application."""
    settings = get_settings()

    # Configure logging.
    # `logging.basicConfig` does not accept a `defaults` kwarg (that belongs to
    # `logging.Formatter`).  Instead we configure with a plain format and use a
    # custom Formatter that injects %(request_id)s via its own defaults mapping,
    # then attach the RequestIdFilter to every handler so the field is populated
    # from the thread-local set by the ASGI middleware.
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    log_format = "%(asctime)s %(levelname)s [%(name)s] [%(request_id)s] %(message)s"

    # Only configure if no handlers are set yet (avoids double-formatting in tests
    # that call create_app() repeatedly).
    if not logging.root.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(log_format, defaults={"request_id": ""})
        handler.setFormatter(formatter)
        logging.root.addHandler(handler)
        logging.root.setLevel(log_level)
    else:
        # Already configured (e.g. pytest captured handler); just ensure level.
        logging.root.setLevel(log_level)
        # Ensure any existing handlers have a formatter that knows request_id.
        for h in logging.root.handlers:
            if h.formatter is None or "request_id" not in (h.formatter._fmt or ""):
                h.setFormatter(
                    logging.Formatter(log_format, defaults={"request_id": ""})
                )

    add_request_id_filter()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        live_settings = _app.dependency_overrides.get(get_settings, get_settings)()
        diag = evaluate_readiness(live_settings)
        if diag["ready"]:
            try:
                get_model_metrics_overview(live_settings)
            except Exception as exc:
                logger.warning("Metrics pre-warm skipped: %s", type(exc).__name__)
            logger.info(
                "Startup readiness OK (env=%s, model_loaded=%s, storage=%s)",
                live_settings.environment,
                diag["model_loaded"],
                diag["storage_ok"],
            )
        else:
            logger.warning("Startup readiness degraded: %s", diag["detail"])
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend API for CodeChange Intelligence — Git data acquisition, "
            "SZZ defect labeling, ML defect-risk prediction, and SHAP explainability."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "Authorization", "X-API-Key"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_size_and_timing_middleware(request: Request, call_next):
        active_settings = app.dependency_overrides.get(get_settings, get_settings)()
        content_len = request.headers.get("content-length")
        if content_len:
            try:
                if int(content_len) > active_settings.max_request_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": (
                                    f"Request payload exceeds limit of "
                                    f"{active_settings.max_request_body_bytes} bytes."
                                ),
                                "details": None,
                            }
                        },
                    )
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": {
                            "code": "invalid_content_length",
                            "message": "Invalid Content-Length header.",
                            "details": None,
                        }
                    },
                )

        if request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > active_settings.max_request_body_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "payload_too_large",
                            "message": (
                                f"Request payload exceeds limit of "
                                f"{active_settings.max_request_body_bytes} bytes."
                            ),
                            "details": None,
                        }
                    },
                )

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000.0
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith(active_settings.api_v1_prefix):
            response.headers.setdefault("Cache-Control", "no-store")
        logger.info(
            "%s %s -> %d (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    register_exception_handlers(app)
    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(health_router)
    app.include_router(status_router, prefix=settings.api_v1_prefix)
    app.include_router(repositories_router, prefix=settings.api_v1_prefix)
    app.include_router(prediction_router, prefix=settings.api_v1_prefix)
    app.include_router(experimental_router, prefix=settings.api_v1_prefix)
    app.include_router(explanations_router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root_redirect():
        """Redirect browsers that land on the backend root to the API docs."""
        return JSONResponse(
            status_code=200,
            content={
                "service": settings.app_name,
                "version": settings.app_version,
                "status": "running",
                "note": (
                    "This is the CodeChange Intelligence REST API. "
                    "Open the frontend application at http://localhost:5173 (dev) "
                    "or http://localhost:8080 (Docker). "
                    "API documentation is available at /docs."
                ),
                "links": {
                    "docs": "/docs",
                    "health": "/health",
                    "readiness": "/ready",
                    "api_status": "/api/v1/status",
                },
            },
        )

    return app


def _wrap_with_request_id(application):
    """Return the application wrapped in the request-ID ASGI middleware."""
    return request_id_middleware(application)


app = create_app()
# Wrap with the ASGI request-ID middleware so every request gets a correlation ID
# regardless of which router handles it. TestClient wraps the same ASGI callable.
app = request_id_middleware(app)
