import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type {
  CrossRepoEvaluationResponse,
  MetricsOverviewResponse,
} from '../../../types/api';
import { ModelInsightsPage } from '../ModelInsightsPage';

const MOCK_METRICS: MetricsOverviewResponse = {
  repository_id: 'fastapi',
  selected_model_name: 'random_forest',
  selected_model_display_name: 'Random Forest',
  model_version: '0.1.0',
  selected_threshold: 0.7,
  trained_at_utc: '2026-12-06T12:00:00+00:00',
  feature_count: 68,
  probability_calibrated: false,
  splits: {
    train: {
      name: 'train',
      count: 4761,
      positive_count: 39,
      negative_count: 4722,
      positive_rate: 0.008192,
      start_timestamp_utc: '2018-12-05T00:00:00+00:00',
      end_timestamp_utc: '2022-01-01T00:00:00+00:00',
      warning: null,
    },
  },
  unknown_excluded_count: 1390,
  models: [
    {
      name: 'random_forest',
      display_name: 'Random Forest',
      status: 'trained',
      frozen_threshold: 0.7,
      validation_metrics: {
        pr_auc: 0.087,
        roc_auc: 0.85,
        precision: 0.5,
        recall: 0.25,
        f1_score: 0.333,
        accuracy: 0.99,
        false_positive_rate: 0.001,
        brier_score: 0.02,
      },
      test_metrics: {
        pr_auc: 0.422,
        roc_auc: 0.972,
        precision: 0.667,
        recall: 0.074,
        f1_score: 0.133,
        accuracy: 0.974,
        false_positive_rate: 0.001,
        brier_score: 0.024,
      },
    },
  ],
  confusion_matrices: {
    random_forest: {
      frozen_threshold: 0.7,
      validation: { tn: 1016, fp: 1, fn: 3, tp: 1 },
      test: { tn: 992, fp: 1, fn: 25, tp: 2 },
    },
  },
  global_feature_importance: [
    {
      rank: 1,
      feature: 'ast_max_nesting_depth_max',
      mean_abs_shap: 0.0556,
      mean_shap: -0.0516,
      std_shap: 0.01,
      min_shap: -0.1,
      max_shap: 0.05,
      positive_share: 0.2,
      negative_share: 0.8,
      mean_positive_impact: 0.03,
      mean_negative_impact: -0.05,
    },
  ],
  limitations: ['Trained solely on fastapi/fastapi commit history.'],
};

const MOCK_CROSS_REPO_OK: CrossRepoEvaluationResponse = {
  available: true,
  production_default_model: 'random_forest',
  auto_promote_experimental: false,
  within_repository_temporal: [
    {
      repository_id: 'fastapi',
      status: 'evaluated',
      dataset_summary: {
        total_records: 8192,
        eligible_count: 6802,
        positive_count: 70,
        negative_count: 6732,
        unknown_excluded_count: 1390,
        positive_prevalence: 0.010291,
      },
      models: [
        {
          name: 'random_forest',
          display_name: 'Random Forest',
          frozen_threshold: 0.7,
          validation_metrics: {
            pr_auc: 0.087,
            roc_auc: 0.85,
            precision: 0.5,
            recall: 0.25,
            f1_score: 0.333,
            accuracy: 0.99,
            false_positive_rate: 0.001,
            brier_score: 0.024,
          },
          test_metrics: {
            pr_auc: 0.422,
            roc_auc: 0.972,
            precision: 0.667,
            recall: 0.074,
            f1_score: 0.133,
            accuracy: 0.974,
            false_positive_rate: 0.001,
            brier_score: 0.024,
          },
        },
      ],
    },
    {
      repository_id: 'click',
      status: 'insufficient_positive_labels',
      models: [],
    },
  ],
  cross_repository_frozen_transfer: {
    source_training_repository: 'fastapi',
    production_selected_model: 'random_forest',
    retrained_or_tuned_on_target: false,
    repositories: [
      {
        repository_id: 'httpx',
        positive_count: 75,
        negative_count: 1282,
        unknown_excluded_count: 172,
        positive_prevalence: 0.055269,
        sparse_positive_warning: null,
        models: [
          {
            name: 'random_forest',
            is_production_selected: true,
            frozen_fastapi_threshold: 0.7,
            metrics: {
              pr_auc: 0.251,
              roc_auc: 0.816,
              precision: 0.278,
              recall: 0.133,
              f1_score: 0.18,
              accuracy: 0.93,
              false_positive_rate: 0.02,
              brier_score: 0.092,
            },
          },
        ],
      },
      {
        repository_id: 'click',
        positive_count: 2,
        negative_count: 2667,
        unknown_excluded_count: 747,
        positive_prevalence: 0.000749,
        sparse_positive_warning:
          'Only 2 positive commits (< 10); metrics carry high sampling uncertainty.',
        models: [],
      },
    ],
  },
  leave_one_repository_out: {
    status: 'evaluated',
    eligible_repositories: ['fastapi', 'httpx', 'hono'],
    folds: [
      {
        held_out_repository: 'hono',
        training_repositories: ['fastapi', 'httpx'],
        train_samples: 6935,
        train_positives: 117,
        val_samples: 1224,
        val_positives: 28,
        held_out_samples: 1964,
        held_out_positives: 184,
        held_out_prevalence: 0.093686,
        selected_on_validation_model: 'xgboost',
        models: [
          {
            name: 'xgboost',
            display_name: 'XGBoost',
            frozen_threshold: 0.6,
            validation_metrics: {
              pr_auc: 0.2,
              roc_auc: 0.8,
              precision: 0.3,
              recall: 0.3,
              f1_score: 0.3,
              accuracy: 0.9,
              false_positive_rate: 0.02,
              brier_score: 0.05,
            },
            held_out_metrics: {
              pr_auc: 0.114,
              roc_auc: 0.541,
              precision: 0,
              recall: 0,
              f1_score: 0,
              accuracy: 0.906,
              false_positive_rate: 0.001,
              brier_score: 0.094,
            },
          },
        ],
      },
    ],
  },
  calibration_analysis: {
    fit_split: 'fastapi_validation_only',
    fit_samples: 1021,
    fit_positives: 4,
    calibration_caveat: 'FastAPI validation split has only 4 positive samples.',
    source_model: 'random_forest',
    evaluations: {
      fastapi_test: {
        sample_count: 1020,
        positive_count: 27,
        uncalibrated: {
          brier_score: 0.0245,
          mean_abs_bin_error: 0.074,
          mean_predicted_prob: 0.056,
          observed_positive_rate: 0.026,
          bins: [],
        },
        platt_sigmoid: {
          brier_score: 0.0207,
          mean_abs_bin_error: 0.037,
          mean_predicted_prob: 0.012,
          observed_positive_rate: 0.026,
          bins: [],
        },
        isotonic: {
          brier_score: 0.0215,
          mean_abs_bin_error: 0.083,
          mean_predicted_prob: 0.01,
          observed_positive_rate: 0.026,
          bins: [],
        },
        threshold_sensitivity: [],
      },
    },
  },
  domain_shift_analysis: {
    baseline_repository: 'fastapi_train_split',
    repositories: [
      {
        repository_id: 'hono',
        sample_count: 1964,
        baseline_train_count: 4761,
        substantial_domain_shift_flagged: true,
        shifted_feature_fraction_ks_ge_0_30: 0.5735,
        mean_abs_missing_rate_delta: 0.15,
        python_ast_coverage_base: 0.13,
        python_ast_coverage_external: 0.0,
        commit_churn_median_base: 2,
        commit_churn_median_external: 17,
        label_prevalence_base: 0.0082,
        label_prevalence_external: 0.0937,
        label_prevalence_delta: 0.0855,
        top_drifted_features: [
          {
            feature: 'ast_max_nesting_depth_max',
            ks_statistic: 1.0,
            ks_p_value: 0,
            z_mean_shift: 1.0,
            missing_rate_delta: 0.87,
          },
        ],
      },
    ],
  },
  shap_stability_analysis: {
    explainer_method: 'TreeExplainer(tree_path_dependent, probability)',
    sample_size_per_repo: 250,
    disclaimer: 'SHAP attributions explain fitted model behavior, not causal proof.',
    comparisons: [
      {
        repository_id: 'httpx',
        spearman_rank_correlation: 0.9535,
        top10_overlap_count: 9,
        top10_jaccard: 0.8182,
        shared_top10_features: ['ast_max_nesting_depth_max'],
        top5_features: [],
      },
    ],
  },
  experimental_registry: {
    schema_version: '1.0',
    production_default_model: 'random_forest',
    auto_promote_experimental: false,
    notes: [],
    models: [
      {
        model_id: 'exp-loro-excl-hono-xgboost',
        base_algorithm: 'xgboost',
        training_repositories: ['fastapi', 'httpx'],
        held_out_repository: 'hono',
        validation_strategy: 'leave_one_repository_out',
        selected_threshold: 0.6,
        calibration_status: 'uncalibrated',
        is_production_default: false,
        artifact_filename: 'exp-loro-excl-hono-xgboost.joblib',
        evaluation_metrics: { pr_auc: 0.114 },
      },
    ],
  },
};

function renderInsightsPage() {
  const outletCtx: WorkspaceOutletContext = {
    selectedRepo: {
      id: 'fastapi',
      name: 'fastapi',
      owner: 'fastapi',
      branch: 'master',
      lastCommit: '1111111',
      lastCommitSummary: 'fix: test commit',
      filesTracked: 100,
      commitsIndexed: 8192,
      illustrativeRisk: 'Low',
      illustrativeScore: 0.1,
      primaryLanguage: 'Python',
      recentActivity: [],
    },
    setSelectedRepo: vi.fn(),
    backendRepositories: [],
    reposLoading: false,
    reposError: null,
    refreshRepositories: vi.fn(),
  };

  return render(
    <MemoryRouter initialEntries={['/app/model-insights']}>
      <Routes>
        <Route element={<Outlet context={outletCtx} />}>
          <Route path="/app/model-insights" element={<ModelInsightsPage />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('ModelInsightsPage Cross-Repository Generalization', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS);
    vi.spyOn(metricsService, 'fetchCrossLanguageEvaluation').mockResolvedValue({
      available: false,
      production_default_model: 'random_forest',
      production_threshold: 0.7,
      auto_promote_experimental: false,
      supported_languages: [],
      dataset_summary: [],
    });
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 0,
      returned_count: 0,
      commits: [],
    });
  });

  it('renders cross-repo transfer, LORO, calibration, drift, SHAP stability, and experimental registry', async () => {
    vi.spyOn(metricsService, 'fetchCrossRepoEvaluation').mockResolvedValue(
      MOCK_CROSS_REPO_OK,
    );

    renderInsightsPage();

    await waitFor(() => {
      expect(
        screen.getByText(/Cross-Repository Validation, LORO & Domain Shift/i),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/Prod Default: random_forest/i)).toBeInTheDocument();
    expect(screen.getByText(/Auto-Promote: Disabled/i)).toBeInTheDocument();
    expect(screen.getByText(/Only 2 positive commits/i)).toBeInTheDocument();
    expect(screen.getByText(/Spearman ρ = 0.954/i)).toBeInTheDocument();
    expect(screen.getByText('exp-loro-excl-hono-xgboost')).toBeInTheDocument();
  });

  it('shows honest empty state when cross-repository evaluation artifacts are unavailable', async () => {
    vi.spyOn(metricsService, 'fetchCrossRepoEvaluation').mockResolvedValue({
      available: false,
      production_default_model: 'random_forest',
      auto_promote_experimental: false,
      within_repository_temporal: [],
      message: 'Cross-repository experimental evaluation artifacts have not been generated yet.',
    });

    renderInsightsPage();

    await waitFor(() => {
      expect(
        screen.getByText(/Cross-repository evaluation artifacts unavailable/i),
      ).toBeInTheDocument();
    });
  });
});
