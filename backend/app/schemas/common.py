from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: str = Field(json_schema_extra={"example": "ok"})
    app_name: str
    version: str
    environment: str
    app_alive: bool = True
    model_loaded: bool = False
    model_artifacts_available: bool = False
    storage_available: bool = False
    timestamp_utc: datetime


class ReadinessResponse(BaseModel):
    status: str = Field(json_schema_extra={"example": "ready"})
    app_name: str
    version: str
    environment: str
    app_alive: bool = True
    model_artifacts_available: bool
    model_loaded: bool
    storage_available: bool
    checks: dict[str, bool]
    detail: str
    timestamp_utc: datetime


class StatusResponse(BaseModel):
    status: str = Field(json_schema_extra={"example": "phase_8_2_data_pipeline"})
    app_name: str
    version: str
    api_prefix: str
    github_token_configured: bool
    candidate_repositories_count: int
    data_dirs_ready: bool
    observation_window_days: int
    ml_model_status: str = "not_trained"
    timestamp_utc: datetime
