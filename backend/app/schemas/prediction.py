"""Typed Pydantic schemas for repository indexing, predictions, analysis, history, and metrics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

RiskCategory = Literal["Low", "Medium", "High", "Critical"]
ClassificationResult = Literal["defect_risk_elevated", "below_threshold"]


class PredictRequest(BaseModel):
    repository_id: str = Field(default="fastapi", min_length=1, max_length=64)
    commit_sha: str = Field(min_length=1, max_length=64)
    record_history: bool = True


class AnalyzeRequest(BaseModel):
    repository_id: str = Field(default="fastapi", min_length=1, max_length=64)
    commit_sha: str | None = Field(default=None, min_length=1, max_length=64)


class RepositorySummaryItem(BaseModel):
    repository_id: str
    full_name: str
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
    mvp_scope_note: str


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
    commit_sha: str
    short_sha: str
    commit_timestamp_utc: str
    author_name: str
    message_headline: str
    risk_probability: float
    risk_category: RiskCategory
    predicted_class: int
    threshold_used: float
    model_name: str
    model_version: str
    probability_calibrated: bool
    explanation_available: bool
    analyzed_at_utc: str


class HistoryListResponse(BaseModel):
    repository_id: str | None
    total_count: int
    records: list[HistoryRecordItem]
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
