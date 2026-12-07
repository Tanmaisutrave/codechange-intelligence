from datetime import datetime, timezone
import json
from pathlib import Path
from fastapi import APIRouter, Depends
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


@router.get("/status", response_model=StatusResponse, summary="Pipeline and backend status")
def get_status(settings: Settings = Depends(get_settings)) -> StatusResponse:
    """Return backend phase status, GitHub credential readiness, and data directory status."""
    dirs_ready = (
        settings.raw_data_dir.exists()
        and settings.processed_data_dir.exists()
        and settings.manifests_dir.exists()
    )
    return StatusResponse(
        status="phase_8_2_data_pipeline",
        app_name=settings.app_name,
        version=settings.app_version,
        api_prefix=settings.api_v1_prefix,
        github_token_configured=bool(settings.github_token and settings.github_token.strip()),
        candidate_repositories_count=_count_candidates(),
        data_dirs_ready=dirs_ready,
        observation_window_days=settings.observation_window_days,
        ml_model_status="not_trained",
        timestamp_utc=datetime.now(timezone.utc),
    )
