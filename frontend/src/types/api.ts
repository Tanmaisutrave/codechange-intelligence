export type RiskCategory = 'Low' | 'Medium' | 'High' | 'Critical';
export type ClassificationResult = 'defect_risk_elevated' | 'below_threshold';
export type IndexingStatus = 'pending' | 'cloning' | 'indexing' | 'ready' | 'failed';
export type RepositorySourceType = 'baseline_corpus' | 'onboarded_https';
export type ModelDomainStatus = 'in_domain_baseline' | 'experimental_cross_repository';

export interface CreateRepositoryRequest {
  repository_url: string;
  display_name?: string;
  default_branch?: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  app_alive?: boolean;
  model_loaded: boolean;
  model_artifacts_available?: boolean;
  storage_available?: boolean;
  timestamp_utc: string;
}

export interface ReadinessResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  app_alive: boolean;
  model_artifacts_available: boolean;
  model_loaded: boolean;
  storage_available: boolean;
  checks: Record<string, boolean>;
  detail: string;
  timestamp_utc: string;
}

export interface StatusResponse {
  status: string;
  app_name: string;
  version: string;
  api_prefix: string;
  github_token_configured: boolean;
  candidate_repositories_count: number;
  data_dirs_ready: boolean;
  observation_window_days: number;
  ml_model_status: string;
  timestamp_utc: string;
}

export interface RepositorySummaryItem {
  repository_id: string;
  full_name: string;
  display_name?: string | null;
  repository_url?: string | null;
  source_type?: RepositorySourceType;
  is_baseline_corpus?: boolean;
  indexing_status?: IndexingStatus;
  default_branch: string | null;
  head_sha: string | null;
  commits_count: number;
  issues_count: number | null;
  pull_requests_count: number | null;
  language: string | null;
  license_spdx: string | null;
  git_repo_available: boolean;
  features_indexed: boolean;
  model_ready: boolean;
  earliest_commit_utc: string | null;
  latest_commit_utc: string | null;
  extraction_timestamp_utc: string | null;
  last_indexed_utc?: string | null;
  indexing_error?: string | null;
  feature_availability?: Record<string, unknown> | null;
  domain_warning?: string | null;
  mvp_scope_note: string;
}

export interface RepositoryStatusResponse {
  repository_id: string;
  full_name: string;
  repository_url?: string | null;
  source_type: RepositorySourceType;
  indexing_status: IndexingStatus;
  progress_stage: string;
  default_branch: string | null;
  head_sha: string | null;
  commits_count: number;
  features_indexed: boolean;
  model_ready: boolean;
  last_indexed_utc: string | null;
  error_message: string | null;
  feature_availability?: Record<string, unknown> | null;
  domain_warning?: string | null;
}

export interface RepositoryCreateResponse {
  repository: RepositorySummaryItem;
  status: RepositoryStatusResponse;
  message: string;
}

export interface RepositoryListResponse {
  repositories: RepositorySummaryItem[];
  total_count: number;
}

export interface CommitSummaryItem {
  commit_sha: string;
  short_sha: string;
  repository_id: string;
  author_name: string;
  timestamp_epoch: number;
  timestamp_utc: string;
  message_headline: string;
  files_changed: number;
  additions: number;
  deletions: number;
  is_merge_commit: boolean;
  features_indexed: boolean;
}

export interface RepositoryCommitsResponse {
  repository_id: string;
  total_commits: number;
  returned_count: number;
  commits: CommitSummaryItem[];
}

export interface PredictionResponse {
  commit_sha: string;
  repository_id: string;
  risk_probability: number;
  risk_category: RiskCategory;
  classification_result: ClassificationResult;
  predicted_class: number;
  model_name: string;
  model_version: string;
  threshold_used: number;
  probability_calibrated: boolean;
  calibration_note: string;
  prediction_timestamp: string;
  feature_validation_status: string;
  feature_count_used: number;
  missing_feature_count: number;
  missing_features: string[];
  inference_source: string;
  is_external_repository?: boolean;
  model_domain_status?: ModelDomainStatus;
  domain_warning?: string | null;
  feature_availability_note?: string | null;
}

export interface ChangedFileIndicator {
  path: string;
  previous_path: string | null;
  status: string;
  additions: number;
  deletions: number;
  is_binary: boolean;
  scope_note: string;
}

export interface AnalyzedCommitInfo {
  commit_sha: string;
  short_sha: string;
  author_name: string;
  timestamp_utc: string;
  message_headline: string;
  files_changed: number;
  additions: number;
  deletions: number;
  parent_count: number;
}

export interface AnalyzeResponse {
  repository: RepositorySummaryItem;
  analyzed_commit: AnalyzedCommitInfo;
  prediction: PredictionResponse;
  changed_files: ChangedFileIndicator[];
  file_risk_model_supported: boolean;
  file_risk_limitation: string;
  explanation_available: boolean;
  explanation_endpoint: string;
}

export interface HistoryRecordItem {
  analysis_id: string;
  repository_id: string;
  commit_sha: string;
  short_sha: string;
  commit_timestamp_utc: string;
  author_name: string;
  message_headline: string;
  risk_probability: number;
  risk_category: RiskCategory;
  predicted_class: number;
  threshold_used: floatOrNum;
  model_name: string;
  model_version: string;
  probability_calibrated: boolean;
  explanation_available: boolean;
  analyzed_at_utc: string;
  is_external_repository?: boolean;
  model_domain_status?: string;
}

type floatOrNum = number;

export interface HistoryListResponse {
  repository_id: string | null;
  total_count: number;
  records: HistoryRecordItem[];
  persistence_note: string;
}

export interface SplitStats {
  name: string;
  count: number;
  positive_count: number;
  negative_count: number;
  positive_rate: number;
  start_timestamp_utc: string;
  end_timestamp_utc: string;
  warning: string | null;
}

export interface ModelMetricSnapshot {
  pr_auc: number | null;
  roc_auc: number | null;
  precision: number;
  recall: number;
  f1_score: number;
  accuracy: number;
  false_positive_rate: number;
  brier_score: number;
}

export interface ModelComparisonEntry {
  name: string;
  display_name: string;
  status: string;
  reason?: string | null;
  hyperparameters?: Record<string, unknown>;
  frozen_threshold?: number;
  train_temporal_cv?: {
    computed: boolean;
    fold_pr_aucs: number[];
    mean_pr_auc: number | null;
    reason: string | null;
  };
  validation_metrics?: ModelMetricSnapshot;
  test_metrics?: ModelMetricSnapshot;
}

export interface GlobalFeatureImportanceItem {
  rank: number;
  feature: string;
  mean_abs_shap: number;
  mean_shap: number;
  std_shap: number;
  min_shap: number;
  max_shap: number;
  positive_share: number;
  negative_share: number;
  mean_positive_impact: number;
  mean_negative_impact: number;
}

export interface ConfusionCounts {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface MetricsOverviewResponse {
  repository_id: string;
  selected_model_name: string;
  selected_model_display_name: string;
  model_version: string;
  selected_threshold: number;
  trained_at_utc: string;
  feature_count: number;
  probability_calibrated: boolean;
  splits: Record<string, SplitStats>;
  unknown_excluded_count: number;
  models: ModelComparisonEntry[];
  confusion_matrices: Record<
    string,
    {
      frozen_threshold: number;
      validation: ConfusionCounts;
      test: ConfusionCounts;
    }
  >;
  global_feature_importance: GlobalFeatureImportanceItem[];
  limitations: string[];
}

export interface ContributorDetail {
  feature: string;
  raw_value: number | null;
  is_missing: boolean;
  base_shap: number;
  missing_indicator_shap: number;
  shap_value: number;
  statement: string;
}

export interface CommitExplanationResponse {
  commit_sha: string;
  repository_id: string;
  predicted_risk_probability: number;
  selected_threshold: number;
  predicted_class: number;
  model_name: string;
  explainer_method: string;
  output_space: string;
  base_value: number;
  shap_values: Record<string, number>;
  feature_values: Record<string, number | null>;
  top_positive_contributors: ContributorDetail[];
  top_negative_contributors: ContributorDetail[];
  explanation_summary: {
    headline: string;
    positive_risk_statements: string[];
    negative_risk_statements: string[];
    disclaimer: string;
  };
  additivity_check: {
    reconstructed_probability: number;
    additivity_abs_error: number;
    tolerance: number;
    passed: boolean;
  };
  is_external_repository?: boolean;
  model_domain_status?: string;
  domain_warning?: string | null;
}
