"""Typed Pydantic schemas for opt-in experimental multi-language prediction APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

from app.schemas.prediction import ClassificationResult, RiskCategory

ExperimentalSchemaId = Literal["lang_agnostic_v1", "lang_aware_v1"]


class ExperimentalModelInfo(BaseModel):
    model_id: str
    model_version: str
    base_algorithm: str
    feature_schema_version: str
    supported_languages: list[str]
    training_repositories: list[str]
    training_time_range: dict[str, str] | None = None
    validation_metrics: dict[str, Any] = Field(default_factory=dict)
    evaluation_metrics: dict[str, Any] = Field(default_factory=dict)
    evaluation_dataset_identifiers: list[str] = Field(default_factory=list)
    selected_threshold: float
    calibration_status: str
    artifact_sha256: str
    artifact_filename: str | None = None
    experimental_status: str = "experimental_opt_in"
    is_production_default: bool = False


class ExperimentalModelListResponse(BaseModel):
    available: bool
    auto_promote_experimental: bool = False
    production_default_model: str = "random_forest"
    production_threshold: float = 0.70
    supported_schemas: list[str] = Field(default_factory=list)
    parser_capabilities: dict[str, dict[str, Any]] = Field(default_factory=dict)
    models: list[ExperimentalModelInfo] = Field(default_factory=list)
    message: str | None = None


class ExperimentalPredictRequest(BaseModel):
    repository_id: str = Field(min_length=1, max_length=64)
    commit_sha: str | None = Field(default=None, min_length=7, max_length=64)
    experimental_model_id: str = Field(min_length=1, max_length=128)
    feature_schema_version: ExperimentalSchemaId = "lang_agnostic_v1"


class ExperimentalPredictResponse(BaseModel):
    repository_id: str
    commit_sha: str
    experimental_model_id: str
    model_version: str
    feature_schema_version: str
    predicted_risk_score: float
    risk_category: RiskCategory
    classification_result: ClassificationResult
    predicted_class: int
    prediction_threshold: float
    calibration_status: str
    probability_calibrated: bool
    calibration_note: str
    prediction_timestamp: datetime
    language_composition: dict[str, Any]
    parser_coverage: dict[str, Any]
    missing_feature_count: int
    missing_features: list[str]
    unsupported_language_count: int
    feature_count_used: int
    artifact_checksum_sha256: str
    inadequate_feature_coverage: bool
    experimental_only: bool = True
    is_production_default: bool = False
    experimental_warning: str
    quality_warnings: list[str] = Field(default_factory=list)
    evaluation_context: dict[str, Any]
