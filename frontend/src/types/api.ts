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
  progress_stage?: string;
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

export type HistoryAnalysisSource = 'predict' | 'analyze' | 'unknown';
export type HistoryPredictionStatus = 'succeeded' | 'failed';
export type HistorySortBy =
  | 'analyzed_at_utc'
  | 'risk_probability'
  | 'risk_tier'
  | 'repository_name';
export type HistorySortOrder = 'asc' | 'desc';
export type HistoryRiskTierFilter = 'ALL' | 'HIGH' | 'CRITICAL' | 'MEDIUM' | 'LOW';

export interface HistoryRecordItem {
  analysis_id: string;
  repository_id: string;
  repository_name?: string | null;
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
  analysis_source?: HistoryAnalysisSource;
  prediction_status?: HistoryPredictionStatus;
  idempotency_key?: string | null;
  is_external_repository?: boolean;
  model_domain_status?: string;
}

type floatOrNum = number;

export interface HistoryAppliedFilters {
  repository_id: string | null;
  search: string | null;
  risk_tier: string | null;
  model_name: string | null;
  analysis_source: HistoryAnalysisSource | null;
  prediction_status: HistoryPredictionStatus | null;
  date_from: string | null;
  date_to: string | null;
  sort_by: HistorySortBy;
  sort_order: HistorySortOrder;
}

export interface HistorySummaryStats {
  total_records: number;
  high_risk_count: number;
  critical_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  distinct_repositories: number;
  distinct_commits: number;
  scope: 'all' | 'filtered';
}

export interface HistoryListResponse {
  repository_id: string | null;
  total_count: number;
  returned_count?: number;
  limit?: number;
  offset?: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  has_more?: boolean;
  has_next_page?: boolean;
  has_previous_page?: boolean;
  records: HistoryRecordItem[];
  applied_filters?: HistoryAppliedFilters;
  summary?: HistorySummaryStats;
  persistence_note: string;
}

export interface HistoryQueryParams {
  repositoryId?: string;
  search?: string;
  riskTier?: Exclude<HistoryRiskTierFilter, 'ALL'>;
  modelName?: string;
  analysisSource?: HistoryAnalysisSource;
  predictionStatus?: HistoryPredictionStatus;
  dateFrom?: string;
  dateTo?: string;
  sortBy?: HistorySortBy;
  sortOrder?: HistorySortOrder;
  page?: number;
  pageSize?: number;
  limit?: number;
  offset?: number;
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

export interface ExtendedMetricSnapshot extends ModelMetricSnapshot {
  count?: number;
  positive_count?: number;
  negative_count?: number;
  f05_score?: number;
  positive_prevalence?: number;
  unknown_excluded_count?: number;
}

export interface WithinRepoEvaluationItem {
  repository_id: string;
  status: string;
  reason?: string;
  selected_model_name?: string;
  dataset_summary?: {
    total_records: number;
    eligible_count: number;
    positive_count: number;
    negative_count: number;
    unknown_excluded_count: number;
    positive_prevalence: number;
  };
  models: Array<{
    name: string;
    display_name: string;
    frozen_threshold: number;
    validation_metrics: ExtendedMetricSnapshot;
    test_metrics: ExtendedMetricSnapshot;
  }>;
}

export interface CalibrationMethodSummary {
  brier_score: number;
  mean_abs_bin_error: number | null;
  mean_predicted_prob: number;
  observed_positive_rate: number;
  bins: Array<{
    mean_predicted_prob: number;
    observed_positive_rate: number;
  }>;
}

export interface CrossRepoEvaluationResponse {
  available: boolean;
  generated_at_utc?: string | null;
  production_default_model: string;
  auto_promote_experimental: boolean;
  production_model?: {
    repository_id: string;
    selected_model_name: string;
    selected_threshold: number;
    calibration_status: string;
    is_production_default: boolean;
  } | null;
  dataset_cohort?: {
    eligible_supervised?: Array<{
      repository_id: string;
      total_records: number;
      eligible_count: number;
      positive_count: number;
      negative_count: number;
      unknown_excluded_count: number;
      positive_prevalence: number;
    }>;
    sparse_positive_diagnostics_only?: Array<{
      repository_id: string;
      total_records: number;
      eligible_count: number;
      positive_count: number;
      unknown_excluded_count: number;
      positive_prevalence: number;
      exclusion_reason: string;
    }>;
    inference_only_repositories?: Array<{
      repository_id: string;
      reason: string;
    }>;
  } | null;
  within_repository_temporal: WithinRepoEvaluationItem[];
  cross_repository_frozen_transfer?: {
    source_training_repository: string;
    production_selected_model: string;
    retrained_or_tuned_on_target: boolean;
    repositories: Array<{
      repository_id: string;
      positive_count: number;
      negative_count: number;
      unknown_excluded_count: number;
      positive_prevalence: number;
      sparse_positive_warning?: string | null;
      models: Array<{
        name: string;
        is_production_selected: boolean;
        frozen_fastapi_threshold: number;
        metrics: ExtendedMetricSnapshot;
      }>;
    }>;
  } | null;
  leave_one_repository_out?: {
    status: string;
    eligible_repositories: string[];
    folds: Array<{
      held_out_repository: string;
      training_repositories: string[];
      train_samples: number;
      train_positives: number;
      val_samples: number;
      val_positives: number;
      held_out_samples: number;
      held_out_positives: number;
      held_out_prevalence: number;
      selected_on_validation_model: string;
      models: Array<{
        name: string;
        display_name: string;
        frozen_threshold: number;
        validation_metrics: ExtendedMetricSnapshot;
        held_out_metrics: ExtendedMetricSnapshot;
      }>;
    }>;
  } | null;
  calibration_analysis?: {
    fit_split: string;
    fit_samples: number;
    fit_positives: number;
    calibration_caveat: string;
    source_model: string;
    evaluations: Record<
      string,
      {
        sample_count: number;
        positive_count: number;
        uncalibrated: CalibrationMethodSummary;
        platt_sigmoid: CalibrationMethodSummary;
        isotonic: CalibrationMethodSummary;
        threshold_sensitivity: Array<{
          threshold: number;
          precision: number;
          recall: number;
          f1_score: number;
          fpr: number;
        }>;
      }
    >;
  } | null;
  domain_shift_analysis?: {
    baseline_repository: string;
    repositories: Array<{
      repository_id: string;
      sample_count: number;
      baseline_train_count: number;
      substantial_domain_shift_flagged: boolean;
      shifted_feature_fraction_ks_ge_0_30: number;
      mean_abs_missing_rate_delta: number;
      python_ast_coverage_base: number;
      python_ast_coverage_external: number;
      commit_churn_median_base: number;
      commit_churn_median_external: number;
      label_prevalence_base: number;
      label_prevalence_external: number;
      label_prevalence_delta: number;
      top_drifted_features: Array<{
        feature: string;
        ks_statistic: number;
        ks_p_value: number;
        z_mean_shift: number;
        missing_rate_delta: number;
      }>;
    }>;
  } | null;
  shap_stability_analysis?: {
    explainer_method: string;
    sample_size_per_repo: number;
    disclaimer: string;
    comparisons: Array<{
      repository_id: string;
      spearman_rank_correlation: number;
      top10_overlap_count: number;
      top10_jaccard: number;
      shared_top10_features: string[];
      top5_features: Array<{
        feature: string;
        mean_abs_shap: number;
        rank: number;
      }>;
      stability_warning?: string | null;
    }>;
  } | null;
  experimental_registry?: {
    schema_version: string;
    production_default_model: string;
    auto_promote_experimental: boolean;
    notes: string[];
    models: Array<{
      model_id: string;
      base_algorithm: string;
      training_repositories: string[];
      held_out_repository?: string;
      validation_strategy: string;
      selected_threshold: number;
      calibration_status: string;
      is_production_default: boolean;
      artifact_filename?: string;
      evaluation_metrics: Record<string, unknown>;
    }>;
  } | null;
  message?: string | null;
}

export interface CrossLanguageAblationRow {
  variant: string;
  task_name: string;
  schema_id: string;
  feature_count: number;
  model_name: string;
  add_missing_indicator: boolean;
  imputation_strategy: string;
  training_repositories: string[];
  target_repository: string;
  target_language: string;
  frozen_threshold: number;
  target_positive_count: number;
  target_eligible_count: number;
  target_prevalence: number;
  test_mean_missing_rate: number;
  metrics: ExtendedMetricSnapshot;
  prediction_distribution: {
    mean_prob: number;
    median_prob: number;
    std_prob: number;
    p90_prob: number;
    max_prob: number;
    positive_prediction_rate: number;
    predicted_positive_count: number;
  };
}

export interface CrossLanguageTransferRow extends Omit<CrossLanguageAblationRow, 'variant'> {
  direction: string;
  diagnostic_only?: boolean;
  diagnostic_note?: string;
}

export interface CrossLanguageEvaluationResponse {
  available: boolean;
  generated_at_utc?: string | null;
  production_default_model: string;
  production_threshold: number;
  auto_promote_experimental: boolean;
  production_model_status?: {
    repository_id: string;
    production_default_model: string;
    production_threshold: number;
    production_feature_schema: string;
    auto_promote_experimental: boolean;
  } | null;
  supported_languages: string[];
  parser_capabilities?: Record<
    string,
    { parser_name: string; available: boolean }
  > | null;
  feature_schemas?: Record<
    string,
    { feature_count: number; description: string }
  > | null;
  dataset_summary: Array<{
    repository_id: string;
    total_commits: number;
    positive_count: number;
    negative_count: number;
    unknown_count: number;
    eligible_count: number;
    positive_prevalence: number;
    commits_with_structural_parse: number;
    commits_with_parse_errors: number;
    commits_with_parser_unavailable: number;
    structural_commit_coverage_ratio: number;
    primary_language_counts: Record<string, number>;
  }>;
  frozen_production_transfer?: CrossRepoEvaluationResponse['cross_repository_frozen_transfer'];
  missing_feature_ablation?: {
    source_repository: string;
    classifier: string;
    variants_tested: string[];
    evaluations: CrossLanguageAblationRow[];
  } | null;
  cross_language_transfer_and_loro?: {
    evaluations: CrossLanguageTransferRow[];
  } | null;
  per_language_summary?: Record<
    string,
    Array<{
      direction: string;
      schema_id: string;
      target_repository: string;
      pr_auc: number | null;
      roc_auc: number | null;
      recall: number;
      precision: number;
      brier_score: number;
      positive_prediction_rate: number;
      mean_prob: number;
    }>
  > | null;
  calibration_summary?: {
    calibration_reports: Array<{
      pair: string;
      schema_id: string;
      fit_split: string;
      fit_samples: number;
      fit_positives: number;
      target_repository: string;
      uncalibrated: CalibrationMethodSummary;
      platt_sigmoid: CalibrationMethodSummary;
      isotonic: CalibrationMethodSummary;
    }>;
  } | null;
  shap_stability?: {
    disclaimer: string;
    schemas: Record<
      string,
      {
        explainer_method: string;
        per_repository: Record<
          string,
          {
            language: string;
            missingness_indicator_abs_share: number;
            group_importance_share: Record<string, number>;
            top10_features: Array<{
              feature: string;
              group: string;
              mean_abs_shap: number;
              rank: number;
            }>;
          }
        >;
        comparisons_vs_fastapi: Array<{
          repository_id: string;
          target_language: string;
          spearman_rank_correlation: number;
          top10_overlap_count: number;
        }>;
      }
    >;
  } | null;
  experimental_registry?: CrossRepoEvaluationResponse['experimental_registry'];
  baseline_integrity?: {
    all_baseline_sha256_preserved: boolean;
    verified_at_utc?: string;
  } | null;
  message?: string | null;
}

export type ExperimentalSchemaId = 'lang_agnostic_v1' | 'lang_aware_v1';

export interface ExperimentalModelInfo {
  model_id: string;
  model_version: string;
  base_algorithm: string;
  feature_schema_version: string;
  supported_languages: string[];
  training_repositories: string[];
  training_time_range?: Record<string, string> | null;
  validation_metrics?: Record<string, unknown>;
  evaluation_metrics?: Record<string, unknown>;
  evaluation_dataset_identifiers?: string[];
  selected_threshold: number;
  calibration_status: string;
  artifact_sha256: string;
  artifact_filename?: string | null;
  experimental_status: string;
  is_production_default: boolean;
}

export interface ExperimentalModelListResponse {
  available: boolean;
  auto_promote_experimental: boolean;
  production_default_model: string;
  production_threshold: number;
  supported_schemas: string[];
  parser_capabilities: Record<string, { parser_name: string; available: boolean }>;
  models: ExperimentalModelInfo[];
  message?: string | null;
}

export interface ExperimentalPredictResponse {
  repository_id: string;
  commit_sha: string;
  experimental_model_id: string;
  model_version: string;
  feature_schema_version: string;
  predicted_risk_score: number;
  risk_category: RiskCategory;
  classification_result: ClassificationResult;
  predicted_class: number;
  prediction_threshold: number;
  calibration_status: string;
  probability_calibrated: boolean;
  calibration_note: string;
  prediction_timestamp: string;
  language_composition: {
    total_files: number;
    non_binary_files: number;
    binary_files: number;
    source_code_files: number;
    docs_config_files: number;
    unknown_files: number;
    primary_language: string;
    primary_source_language: string;
    is_mixed_language: boolean;
    counts_by_language: Record<string, number>;
    proportions_by_language: Record<string, number>;
  };
  parser_coverage: {
    structural_parsing_enabled: boolean;
    parsed_files_count: number;
    parse_error_files_count: number;
    parser_unavailable_files_count: number;
    unsupported_or_new_files_count: number;
    structural_coverage_ratio: number | null;
    parser_capabilities: Record<string, { parser_name: string; available: boolean }>;
  };
  missing_feature_count: number;
  missing_features: string[];
  unsupported_language_count: number;
  feature_count_used: number;
  artifact_checksum_sha256: string;
  inadequate_feature_coverage: boolean;
  experimental_only: boolean;
  is_production_default: boolean;
  experimental_warning: string;
  quality_warnings: string[];
  evaluation_context: Record<string, unknown>;
}

export type DependencyNodeKind =
  | 'internal_file'
  | 'external_package'
  | 'unresolved_target';

export type DependencyGraphStatus = 'ready' | 'empty' | 'unavailable' | 'failed';

export type DependencyResolutionStatus = 'internal' | 'external' | 'unresolved';

export interface DependencyGraphNode {
  id: string;
  node_kind: DependencyNodeKind;
  file_path: string;
  file_name: string;
  language: string;
  file_type: string;
  dependency_count: number;
  incoming_count: number;
  outgoing_count: number;
}

export interface DependencyGraphEdge {
  id: string;
  source: string;
  target: string;
  dependency_type: string;
  resolution_status: DependencyResolutionStatus;
  raw_specifier: string;
}

export interface RepositoryDependencyGraphResponse {
  repository_id: string;
  head_sha: string | null;
  generated_at_utc: string | null;
  graph_status: DependencyGraphStatus;
  message: string | null;
  files_scanned: number;
  files_parsed: number;
  files_failed: number;
  internal_nodes_count: number;
  external_nodes_count: number;
  unresolved_nodes_count: number;
  total_nodes_count: number;
  total_edges_count: number;
  internal_edges_count: number;
  external_edges_count: number;
  unresolved_edges_count: number;
  truncated: boolean;
  language_counts: Record<string, number>;
  circular_dependencies: string[][];
  nodes: DependencyGraphNode[];
  edges: DependencyGraphEdge[];
}

export type FileRiskCategory = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNAVAILABLE';
export type FileRiskAnalysisStatus = 'ready' | 'empty' | 'unavailable' | 'failed';
export type FileRiskSortBy =
  | 'risk_score'
  | 'churn'
  | 'commit_count'
  | 'cyclomatic_complexity'
  | 'file_path';
export type FileRiskSortOrder = 'asc' | 'desc';

export interface FileRiskFactorItem {
  factor_key: string;
  label: string;
  normalized_score: number;
  weight: number;
  weighted_contribution: number;
  evidence: string;
}

export interface FileAvailableMetricsItem {
  commit_count: number | null;
  recent_commits_30d: number | null;
  lines_added_total: number | null;
  lines_deleted_total: number | null;
  total_churn: number | null;
  avg_churn_per_commit: number | null;
  distinct_authors_count: number | null;
  last_modified_utc: string | null;
  loc: number | null;
  function_count: number | null;
  max_nesting_depth: number | null;
  cyclomatic_complexity: number | null;
  max_function_length: number | null;
  file_size_bytes: number | null;
  incoming_dependencies: number | null;
  outgoing_dependencies: number | null;
  total_dependencies: number | null;
  in_circular_dependency: boolean;
  structural_parse_status: string | null;
}

export interface FileRiskItem {
  file_path: string;
  file_name: string;
  language: string;
  risk_score: number | null;
  risk_category: FileRiskCategory;
  risk_classification: string;
  indicator_type: string;
  formula_version: string;
  signal_coverage_ratio: number;
  available_signals: string[];
  missing_signals: string[];
  supporting_factors: FileRiskFactorItem[];
  metrics: FileAvailableMetricsItem;
  validation_warnings: string[];
  limitation_note: string | null;
}

export interface RepositoryFileRiskResponse {
  repository_id: string;
  head_sha: string | null;
  analysis_timestamp_utc: string | null;
  analysis_status: FileRiskAnalysisStatus;
  message: string | null;
  indicator_type: string;
  formula_version: string;
  model_scope_note: string;
  classification_boundaries: Record<string, string>;
  total_files: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  unavailable_count: number;
  language_counts: Record<string, number>;
  filtered_count: number;
  returned_count: number;
  limit: number;
  offset: number;
  has_more: boolean;
  truncated: boolean;
  files: FileRiskItem[];
}
