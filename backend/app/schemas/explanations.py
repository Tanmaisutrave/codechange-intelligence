"""Pydantic schemas for local SHAP commit explanation API responses."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class ContributorDetail(BaseModel):
    feature: str
    raw_value: float | int | None
    is_missing: bool
    base_shap: float
    missing_indicator_shap: float
    shap_value: float
    statement: str


class ExplanationSummaryModel(BaseModel):
    headline: str
    positive_risk_statements: list[str]
    negative_risk_statements: list[str]
    disclaimer: str


class AdditivityCheckModel(BaseModel):
    reconstructed_probability: float
    additivity_abs_error: float
    tolerance: float
    passed: bool


class CommitExplanationResponse(BaseModel):
    commit_sha: str
    repository_id: str
    predicted_risk_probability: float
    selected_threshold: float
    predicted_class: int
    model_name: str
    explainer_method: str
    output_space: str
    base_value: float
    shap_values: dict[str, float]
    feature_values: dict[str, Any]
    top_positive_contributors: list[ContributorDetail]
    top_negative_contributors: list[ContributorDetail]
    explanation_summary: ExplanationSummaryModel
    additivity_check: AdditivityCheckModel
    is_external_repository: bool = False
    model_domain_status: str = "in_domain_baseline"
    domain_warning: str | None = None
