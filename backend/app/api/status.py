from datetime import datetime, timezone
import json
from pathlib import Path
from fastapi import APIRouter, Depends
from app.api.health import evaluate_readiness
from app.core.config import Settings, get_settings
from app.schemas.common import StatusResponse

router = APIRouter(tags=["status"])

CANDIDATES_PATH = Path(__file__).resolve().parents[2] / "ml" / "datasets" / "candidates.json"


def _count_candidates() -> int:
    if not CANDIDATES_PATH.exists():
        return 0
    try:
        data = json.loads(CANDIDATES_PATH.read_text(encoding="utf-8"))
        return len(data.get("repositories", []))
    except (OSError, json.JSONDecodeError):
        return 0


def _derive_model_status(*, model_loaded: bool, artifacts_ok: bool) -> str:
    """Map live readiness diagnostics to an honest model status string."""
    if model_loaded:
        return "loaded"
    if artifacts_ok:
        return "artifacts_available_load_failed"
    return "not_trained"


@router.get("/status", response_model=StatusResponse, summary="Pipeline and backend status")
def get_status(settings: Settings = Depends(get_settings)) -> StatusResponse:
    """Return live application, model, and pipeline readiness diagnostics.

    Status reflects the actual runtime state (trained model load, storage,
    and data directories) instead of a hardcoded development phase.
    """
    diag = evaluate_readiness(settings)
    dirs_ready = (
        settings.raw_data_dir.exists()
        and settings.processed_data_dir.exists()
        and settings.manifests_dir.exists()
    )
    ready = bool(diag["ready"])
    model_loaded = bool(diag["model_loaded"])
    artifacts_ok = bool(diag["artifacts_ok"])
    return StatusResponse(
        status="operational" if ready else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        api_prefix=settings.api_v1_prefix,
        github_token_configured=bool(settings.github_token and settings.github_token.strip()),
        candidate_repositories_count=_count_candidates(),
        data_dirs_ready=dirs_ready,
        observation_window_days=settings.observation_window_days,
        ml_model_status=_derive_model_status(
            model_loaded=model_loaded, artifacts_ok=artifacts_ok
        ),
        model_loaded=model_loaded,
        model_artifacts_available=artifacts_ok,
        storage_available=bool(diag["storage_ok"]),
        timestamp_utc=datetime.now(timezone.utc),
    )
