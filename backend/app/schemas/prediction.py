"""Typed Pydantic schemas for repository indexing, predictions, analysis, history, and metrics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

RiskCategory = Literal["Low", "Medium", "High", "Critical"]
ClassificationResult = Literal["defect_risk_elevated", "below_threshold"]
IndexingStatus = Literal["pending", "cloning", "indexing", "ready", "failed"]
RepositorySourceType = Literal["baseline_corpus", "onboarded_https"]
ModelDomainStatus = Literal["in_domain_baseline", "experimental_cross_repository"]
AnalysisSource = Literal["predict", "analyze", "unknown"]
PredictionStatus = Literal["succeeded", "failed"]


class CreateRepositoryRequest(BaseModel):
    repository_url: str = Field(min_length=1, max_length=300)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    default_branch: str | None = Field(default=None, min_length=1, max_length=80)


class PredictRequest(BaseModel):
    repository_id: str = Field(default="fastapi", min_length=1, max_length=64)
    commit_sha: str = Field(min_length=1, max_length=64)
    record_history: bool = True
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=64)


class AnalyzeRequest(BaseModel):
    repository_id: str = Field(default="fastapi", min_length=1, max_length=64)
    commit_sha: str | None = Field(default=None, min_length=1, max_length=64)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=64)


class RepositorySummaryItem(BaseModel):
    repository_id: str
    full_name: str
    display_name: str | None = None
    repository_url: str | None = None
    source_type: RepositorySourceType = "baseline_corpus"
    is_baseline_corpus: bool = True
    indexing_status: IndexingStatus = "ready"
    default_branch: str | None
    head_sha: str | None
    commits_count: int
    issues_count: int | None = None
    pull_requests_count: int | None = None
    language: str | None = None
    license_spdx: str | None = None
    git_repo_available: bool
    features_indexed: bool
    model_ready: bool
    earliest_commit_utc: str | None = None
    latest_commit_utc: str | None = None
    extraction_timestamp_utc: str | None = None
    last_indexed_utc: str | None = None
    indexing_error: str | None = None
    feature_availability: dict[str, Any] | None = None
    domain_warning: str | None = None
    mvp_scope_note: str


class RepositoryStatusResponse(BaseModel):
    repository_id: str
    full_name: str
    repository_url: str | None = None
    source_type: RepositorySourceType
    indexing_status: IndexingStatus
    progress_stage: str
    default_branch: str | None = None
    head_sha: str | None = None
    commits_count: int = 0
    features_indexed: bool = False
    model_ready: bool = False
    last_indexed_utc: str | None = None
    error_message: str | None = None
    feature_availability: dict[str, Any] | None = None
    domain_warning: str | None = None


class RepositoryCreateResponse(BaseModel):
    repository: RepositorySummaryItem
    status: RepositoryStatusResponse
    message: str


class RepositoryListResponse(BaseModel):
    repositories: list[RepositorySummaryItem]
    total_count: int


class CommitSummaryItem(BaseModel):
    commit_sha: str
    short_sha: str
    repository_id: str
    author_name: str
    timestamp_epoch: int
    timestamp_utc: str
    message_headline: str
    files_changed: int
    additions: int
    deletions: int
    is_merge_commit: bool
    features_indexed: bool


class RepositoryCommitsResponse(BaseModel):
    repository_id: str
    total_commits: int
    returned_count: int
    commits: list[CommitSummaryItem]


class PredictionResponse(BaseModel):
    commit_sha: str
    repository_id: str
    risk_probability: float
    risk_category: RiskCategory
    classification_result: ClassificationResult
    predicted_class: int
    model_name: str
    model_version: str
    threshold_used: float
    probability_calibrated: bool
    calibration_note: str
    prediction_timestamp: datetime
    feature_validation_status: str
    feature_count_used: int
    missing_feature_count: int
    missing_features: list[str]
    inference_source: str
    is_external_repository: bool = False
    model_domain_status: ModelDomainStatus = "in_domain_baseline"
    domain_warning: str | None = None
    feature_availability_note: str | None = None
    analysis_id: str | None = None


class ChangedFileIndicator(BaseModel):
    path: str
    previous_path: str | None = None
    status: str
    additions: int
    deletions: int
    is_binary: bool
    scope_note: str


class AnalyzedCommitInfo(BaseModel):
    commit_sha: str
    short_sha: str
    author_name: str
    timestamp_utc: str
    message_headline: str
    files_changed: int
    additions: int
    deletions: int
    parent_count: int


class AnalyzeResponse(BaseModel):
    repository: RepositorySummaryItem
    analyzed_commit: AnalyzedCommitInfo
    prediction: PredictionResponse
    changed_files: list[ChangedFileIndicator]
    file_risk_model_supported: bool = False
    file_risk_limitation: str
    explanation_available: bool
    explanation_endpoint: str


class HistoryRecordItem(BaseModel):
    analysis_id: str
    repository_id: str
    repository_name: str | None = None
    commit_sha: str
    short_sha: str
    commit_timestamp_utc: str
    author_name: str
    message_headline: str
    risk_probability: float = Field(ge=0.0, le=1.0)
    risk_category: RiskCategory
    predicted_class: int = Field(ge=0, le=1)
    threshold_used: float
    model_name: str
    model_version: str
    probability_calibrated: bool
    explanation_available: bool
    analyzed_at_utc: str
    analysis_source: AnalysisSource = "unknown"
    prediction_status: PredictionStatus = "succeeded"
    idempotency_key: str | None = None
    is_external_repository: bool = False
    model_domain_status: str = "in_domain_baseline"


class HistoryAppliedFilters(BaseModel):
    repository_id: str | None = None
    search: str | None = None
    risk_tier: str | None = None
    model_name: str | None = None
    analysis_source: AnalysisSource | None = None
    prediction_status: PredictionStatus | None = None
    date_from: str | None = None
    date_to: str | None = None
    sort_by: Literal[
        "analyzed_at_utc", "risk_probability", "risk_tier", "repository_name"
    ] = "analyzed_at_utc"
    sort_order: Literal["asc", "desc"] = "desc"


class HistorySummaryStats(BaseModel):
    total_records: int = Field(default=0, ge=0)
    high_risk_count: int = Field(default=0, ge=0)
    critical_risk_count: int = Field(default=0, ge=0)
    medium_risk_count: int = Field(default=0, ge=0)
    low_risk_count: int = Field(default=0, ge=0)
    distinct_repositories: int = Field(default=0, ge=0)
    distinct_commits: int = Field(default=0, ge=0)
    scope: Literal["all", "filtered"] = "all"


class HistoryListResponse(BaseModel):
    repository_id: str | None
    total_count: int
    returned_count: int = 0
    limit: int = 100
    offset: int = 0
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=100, ge=1, le=500)
    total_pages: int = Field(default=0, ge=0)
    has_more: bool = False
    has_next_page: bool = False
    has_previous_page: bool = False
    records: list[HistoryRecordItem]
    applied_filters: HistoryAppliedFilters = Field(default_factory=HistoryAppliedFilters)
    summary: HistorySummaryStats = Field(default_factory=HistorySummaryStats)
    persistence_note: str


class MetricsOverviewResponse(BaseModel):
    repository_id: str
    selected_model_name: str
    selected_model_display_name: str
    model_version: str
    selected_threshold: float
    trained_at_utc: str
    feature_count: int
    probability_calibrated: bool
    splits: dict[str, Any]
    unknown_excluded_count: int
    models: list[dict[str, Any]]
    confusion_matrices: dict[str, Any]
    global_feature_importance: list[dict[str, Any]]
    limitations: list[str]


class CrossRepoEvaluationResponse(BaseModel):
    available: bool
    generated_at_utc: str | None = None
    production_default_model: str = "random_forest"
    auto_promote_experimental: bool = False
    production_model: dict[str, Any] | None = None
    dataset_cohort: dict[str, Any] | None = None
    within_repository_temporal: list[dict[str, Any]] = Field(default_factory=list)
    cross_repository_frozen_transfer: dict[str, Any] | None = None
    leave_one_repository_out: dict[str, Any] | None = None
    calibration_analysis: dict[str, Any] | None = None
    domain_shift_analysis: dict[str, Any] | None = None
    shap_stability_analysis: dict[str, Any] | None = None
    experimental_registry: dict[str, Any] | None = None
    message: str | None = None


class CrossLanguageEvaluationResponse(BaseModel):
    available: bool
    generated_at_utc: str | None = None
    production_default_model: str = "random_forest"
    production_threshold: float = 0.70
    auto_promote_experimental: bool = False
    production_model_status: dict[str, Any] | None = None
    supported_languages: list[str] = Field(default_factory=list)
    parser_capabilities: dict[str, Any] | None = None
    feature_schemas: dict[str, Any] | None = None
    dataset_summary: list[dict[str, Any]] = Field(default_factory=list)
    frozen_production_transfer: dict[str, Any] | None = None
    within_repository_comparison: list[dict[str, Any]] = Field(default_factory=list)
    missing_feature_ablation: dict[str, Any] | None = None
    cross_language_transfer_and_loro: dict[str, Any] | None = None
    per_language_summary: dict[str, Any] | None = None
    calibration_summary: dict[str, Any] | None = None
    shap_stability: dict[str, Any] | None = None
    experimental_registry: dict[str, Any] | None = None
    baseline_integrity: dict[str, Any] | None = None
    message: str | None = None
