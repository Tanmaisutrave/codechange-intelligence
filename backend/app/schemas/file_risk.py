"""Pydantic response schemas for file-level heuristic risk classification API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FileRiskCategory = Literal["HIGH", "MEDIUM", "LOW", "UNAVAILABLE"]
FileRiskAnalysisStatus = Literal["ready", "empty", "unavailable", "failed"]


class FileRiskFactorItem(BaseModel):
    """Individual weighted signal contribution within a file's heuristic risk score."""

    factor_key: str
    label: str
    normalized_score: float
    weight: float
    weighted_contribution: float
    evidence: str


class FileAvailableMetricsItem(BaseModel):
    """Sanitized file-level metrics observed from Git history, AST, and dependency graph."""

    commit_count: int | None = None
    recent_commits_30d: int | None = None
    lines_added_total: int | None = None
    lines_deleted_total: int | None = None
    total_churn: int | None = None
    avg_churn_per_commit: float | None = None
    distinct_authors_count: int | None = None
    last_modified_utc: str | None = None
    loc: int | None = None
    function_count: int | None = None
    max_nesting_depth: int | None = None
    cyclomatic_complexity: int | None = None
    max_function_length: int | None = None
    file_size_bytes: int | None = None
    incoming_dependencies: int | None = None
    outgoing_dependencies: int | None = None
    total_dependencies: int | None = None
    in_circular_dependency: bool = False
    structural_parse_status: str | None = None


class FileRiskItem(BaseModel):
    """Classified file-level risk record using Phase 1 deterministic heuristic indicator."""

    file_path: str
    file_name: str
    language: str
    risk_score: float | None = None
    risk_category: FileRiskCategory
    risk_classification: str
    indicator_type: str
    formula_version: str
    signal_coverage_ratio: float
    available_signals: list[str] = Field(default_factory=list)
    missing_signals: list[str] = Field(default_factory=list)
    supporting_factors: list[FileRiskFactorItem] = Field(default_factory=list)
    metrics: FileAvailableMetricsItem
    validation_warnings: list[str] = Field(default_factory=list)
    limitation_note: str | None = None


class RepositoryFileRiskResponse(BaseModel):
    """Paginated, filterable repository-level file risk classification response."""

    repository_id: str
    head_sha: str | None = None
    analysis_timestamp_utc: str | None = None
    analysis_status: FileRiskAnalysisStatus
    message: str | None = None
    indicator_type: str
    formula_version: str
    model_scope_note: str
    classification_boundaries: dict[str, str]
    total_files: int = Field(ge=0)
    high_risk_count: int = Field(ge=0)
    medium_risk_count: int = Field(ge=0)
    low_risk_count: int = Field(ge=0)
    unavailable_count: int = Field(ge=0)
    language_counts: dict[str, int] = Field(default_factory=dict)
    filtered_count: int = Field(ge=0)
    returned_count: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    has_more: bool = False
    truncated: bool = False
    files: list[FileRiskItem] = Field(default_factory=list)
