import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as healthService from '../../../services/healthService';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type {
  CommitExplanationResponse,
  CrossRepoEvaluationResponse,
  MetricsOverviewResponse,
} from '../../../types/api';
import { getFeatureDescription } from '../../../utils/featureDescriptions';
import { ModelInsightsPage } from '../ModelInsightsPage';

const MOCK_METRICS: MetricsOverviewResponse = {
  repository_id: 'fastapi',
  selected_model_name: 'random_forest',
  selected_model_display_name: 'Random Forest',
  model_version: '0.1.0',
  selected_threshold: 0.7,
  trained_at_utc: '2026-12-07T13:55:22.486108+00:00',
  feature_count: 68,
  probability_calibrated: false,
  splits: {
    train: {
      name: 'train',
      count: 4761,
      positive_count: 39,
      negative_count: 4722,
      positive_rate: 0.008192,
      start_timestamp_utc: '2018-12-05T06:56:50+00:00',
      end_timestamp_utc: '2024-11-10T17:12:44+00:00',
      warning: null,
    },
    validation: {
      name: 'validation',
      count: 1021,
      positive_count: 4,
      negative_count: 1017,
      positive_rate: 0.003918,
      start_timestamp_utc: '2024-11-10T17:19:19+00:00',
      end_timestamp_utc: '2025-11-10T20:54:56+00:00',
      warning: null,
    },
    test: {
      name: 'test',
      count: 1020,
      positive_count: 27,
      negative_count: 993,
      positive_rate: 0.026471,
      start_timestamp_utc: '2025-11-10T20:55:20+00:00',
      end_timestamp_utc: '2026-10-21T19:03:13+00:00',
      warning: null,
    },
  },
  unknown_excluded_count: 1390,
  models: [
    {
      name: 'logistic_regression',
      display_name: 'Logistic Regression (Baseline)',
      status: 'trained',
      frozen_threshold: 0.65,
      validation_metrics: {
        pr_auc: 0.288,
        roc_auc: 0.93,
        precision: 0.2,
        recall: 0.25,
        f1_score: 0.222,
        accuracy: 0.993,
        false_positive_rate: 0.004,
        brier_score: 0.008,
      },
      test_metrics: {
        pr_auc: 0.294,
        roc_auc: 0.797,
        precision: 0.36,
        recall: 0.333,
        f1_score: 0.346,
        accuracy: 0.967,
        false_positive_rate: 0.016,
        brier_score: 0.031,
      },
    },
    {
      name: 'random_forest',
      display_name: 'Random Forest',
      status: 'trained',
      frozen_threshold: 0.7,
      validation_metrics: {
        pr_auc: 0.646,
        roc_auc: 0.995,
        precision: 0.667,
        recall: 0.5,
        f1_score: 0.571,
        accuracy: 0.997,
        false_positive_rate: 0.001,
        brier_score: 0.007,
      },
      test_metrics: {
        pr_auc: 0.422,
        roc_auc: 0.972,
        precision: 0.667,
        recall: 0.074,
        f1_score: 0.133,
        accuracy: 0.975,
        false_positive_rate: 0.001,
        brier_score: 0.024,
      },
    },
    {
      name: 'xgboost',
      display_name: 'XGBoost (3.4.1)',
      status: 'skipped',
      reason: 'Example skipped entry on incompatible environment',
    },
  ],
  confusion_matrices: {
    random_forest: {
      frozen_threshold: 0.7,
      validation: { tn: 1016, fp: 1, fn: 2, tp: 2 },
      test: { tn: 992, fp: 1, fn: 25, tp: 2 },
    },
  },
  global_feature_importance: [
    {
      rank: 1,
      feature: 'total_churn',
      mean_abs_shap: 0.052,
      mean_shap: 0.031,
      std_shap: 0.012,
      min_shap: -0.04,
      max_shap: 0.12,
      positive_share: 0.72,
      negative_share: 0.28,
      mean_positive_impact: 0.06,
      mean_negative_impact: -0.02,
    },
    {
      rank: 2,
      feature: 'files_changed',
      mean_abs_shap: 0.031,
      mean_shap: 0.018,
      std_shap: 0.009,
      min_shap: -0.02,
      max_shap: 0.09,
      positive_share: 0.65,
      negative_share: 0.35,
      mean_positive_impact: 0.04,
      mean_negative_impact: -0.01,
    },
  ],
  limitations: ['Trained solely on fastapi/fastapi commit history.'],
};

const SAMPLE_SHA = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa';

const MOCK_EXPLANATION_RISKY: CommitExplanationResponse = {
  commit_sha: SAMPLE_SHA,
  repository_id: 'fastapi',
  predicted_risk_probability: 0.8124,
  selected_threshold: 0.7,
  predicted_class: 1,
  model_name: 'random_forest',
  explainer_method: 'TreeExplainer',
  output_space: 'probability',
  base_value: 0.5,
  shap_values: { total_churn: 0.214, files_changed: -0.042 },
  feature_values: { total_churn: 640, files_changed: 2 },
  top_positive_contributors: [
    {
      feature: 'total_churn',
      raw_value: 640,
      is_missing: false,
      base_shap: 0.214,
      missing_indicator_shap: 0,
      shap_value: 0.214,
      statement: 'Large code churn contributed positively to the predicted risk score.',
    },
  ],
  top_negative_contributors: [
    {
      feature: 'files_changed',
      raw_value: 2,
      is_missing: false,
      base_shap: -0.042,
      missing_indicator_shap: 0,
      shap_value: -0.042,
      statement: 'Limited modified file count reduced the predicted risk score.',
    },
  ],
  explanation_summary: {
    headline: 'Elevated predicted risk driven primarily by code churn.',
    positive_risk_statements: ['Large code churn contributed positively to the predicted risk score.'],
    negative_risk_statements: ['Limited modified file count reduced the predicted risk score.'],
    disclaimer:
      'SHAP attributions describe trained model behavior, not causal proof of a defect.',
  },
  additivity_check: {
    reconstructed_probability: 0.8124,
    additivity_abs_error: 0.0,
    tolerance: 0.001,
    passed: true,
  },
};

const MOCK_CROSS_REPO_EXP: CrossRepoEvaluationResponse = {
  available: true,
  production_default_model: 'random_forest',
  auto_promote_experimental: false,
  within_repository_temporal: [],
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
        evaluation_metrics: { pr_auc: 0.114 },
      },
    ],
  },
};

function renderPage() {
  const outletCtx: WorkspaceOutletContext = {
    selectedRepo: {
      id: 'fastapi',
      name: 'fastapi',
      owner: 'fastapi',
      branch: 'master',
      lastCommit: SAMPLE_SHA.slice(0, 7),
      lastCommitSummary: 'refactor: router core',
      filesTracked: 100,
      commitsIndexed: 8192,
      illustrativeRisk: 'High',
      illustrativeScore: 0.81,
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

describe('ModelInsightsPage — Phase 3 SHAP Explainability & Model Comparison', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(metricsService, 'fetchCrossRepoEvaluation').mockResolvedValue(MOCK_CROSS_REPO_EXP);
    vi.spyOn(metricsService, 'fetchCrossLanguageEvaluation').mockResolvedValue({
      available: false,
      production_default_model: 'random_forest',
      production_threshold: 0.7,
      auto_promote_experimental: false,
      supported_languages: [],
      dataset_summary: [],
    });
    vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({
      status: 'ok',
      app_name: 'CodeChange Intelligence API',
      version: '0.1.0',
      environment: 'development',
      model_loaded: true,
      timestamp_utc: '2026-12-18T17:00:00+00:00',
    });
  });

  it('never fabricates descriptions for unknown features in featureDescriptions helper', () => {
    const known = getFeatureDescription('total_churn');
    expect(known.known).toBe(true);
    expect(known.description).toMatch(/Amount of code changed/i);

    const unknown = getFeatureDescription('completely_unknown_signal_xyz');
    expect(unknown.known).toBe(false);
    expect(unknown.description).toMatch(/Description unavailable/i);
  });

  it('renders global and individual SHAP views with diverging contributions, feature descriptions, and model comparison', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS);
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 1,
      returned_count: 1,
      commits: [
        {
          commit_sha: SAMPLE_SHA,
          short_sha: SAMPLE_SHA.slice(0, 7),
          repository_id: 'fastapi',
          author_name: 'Dev One',
          timestamp_epoch: 1792584000,
          timestamp_utc: '2026-10-21T12:00:00+00:00',
          message_headline: 'refactor: high churn commit',
          files_changed: 2,
          additions: 420,
          deletions: 220,
          is_merge_commit: false,
          features_indexed: true,
        },
      ],
    });
    vi.spyOn(metricsService, 'fetchCommitExplanation').mockResolvedValue(
      MOCK_EXPLANATION_RISKY,
    );

    renderPage();

    // 1. Compare Machine Learning Models section
    const compSection = await screen.findByRole('region', {
      name: /Compare Machine Learning Models/i,
    });
    expect(within(compSection).getByText('Logistic Regression (Baseline)')).toBeInTheDocument();
    expect(within(compSection).getByText('Active Production')).toBeInTheDocument();
    expect(within(compSection).getByText('0.294')).toBeInTheDocument();
    expect(within(compSection).getByText('0.422')).toBeInTheDocument();
    expect(
      within(compSection).getByText(
        /Non-Comparable or Experimental Models Evaluated Separately/i,
      ),
    ).toBeInTheDocument();
    expect(
      within(compSection).getByText(/XGBoost \(3\.4\.1\) \(xgboost\)/i),
    ).toBeInTheDocument();
    expect(within(compSection).getByText(/exp-loro-excl-hono-xgboost/i)).toBeInTheDocument();

    // 2. Global SHAP View ("Which Features Influence the Model Most?")
    const globalSection = screen.getByRole('region', {
      name: /Which Features Influence the Model Most\?/i,
    });
    expect(within(globalSection).getByText('Total Code Churn')).toBeInTheDocument();
    expect(within(globalSection).getByText('62.7% share')).toBeInTheDocument();
    expect(within(globalSection).getByText(/Amount of code changed/i)).toBeInTheDocument();

    // Toggle Contribution stats on #1 feature
    const statButtons = within(globalSection).getAllByRole('button', {
      name: /Contribution stats/i,
    });
    fireEvent.click(statButtons[0]);
    expect(within(globalSection).getByText('72%')).toBeInTheDocument();

    // 3. Individual SHAP View ("Why Was This Commit Classified as Risky?")
    const localSection = screen.getByRole('region', {
      name: /Why Was This Commit Classified as Risky\?/i,
    });
    await waitFor(() => {
      expect(within(localSection).getByText(SAMPLE_SHA)).toBeInTheDocument();
    });
    expect(within(localSection).getByText('Elevated Risk (Class 1)')).toBeInTheDocument();
    expect(within(localSection).getByText('81.24%')).toBeInTheDocument();
    expect(
      within(localSection).getByText(
        /Positive contributions push the prediction toward the positive class, while negative contributions push it away from that class\./i,
      ),
    ).toBeInTheDocument();
    expect(within(localSection).getAllByText('+0.2140')).toHaveLength(2);
    expect(within(localSection).getAllByText('-0.0420')).toHaveLength(2);

    // Expand feature measurement detail inside individual SHAP list
    const measureBtn = within(localSection).getAllByRole('button', {
      name: /What this feature measures/i,
    })[0];
    fireEvent.click(measureBtn);
    expect(within(localSection).getByText(/Amount of code changed/i)).toBeInTheDocument();
  });

  it('handles missing SHAP data, empty model comparison, and local SHAP error/retry cleanly', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue({
      ...MOCK_METRICS,
      models: [],
      global_feature_importance: [],
    });
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 0,
      returned_count: 0,
      commits: [],
    });

    const expSpy = vi
      .spyOn(metricsService, 'fetchCommitExplanation')
      .mockRejectedValueOnce(
        new ApiClientError('SHAP service temporarily unavailable', {
          kind: 'unavailable',
          code: 'shap_unavailable',
          status: 503,
        }),
      )
      .mockResolvedValueOnce(MOCK_EXPLANATION_RISKY);

    renderPage();

    // Empty comparison & missing global SHAP states
    expect(
      await screen.findByText(/No comparable model evaluation results are available/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Global feature importance data is unavailable/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No individual commit SHAP explanation loaded/i),
    ).toBeInTheDocument();

    // Trigger manual SHA query -> error -> retry recovers cleanly
    const shaField = screen.getByLabelText('40-character commit SHA for SHAP');
    fireEvent.change(shaField, { target: { value: SAMPLE_SHA } });
    fireEvent.click(screen.getByRole('button', { name: /Explain SHA/i }));

    await waitFor(() => {
      expect(screen.getByText(/SHAP service temporarily unavailable/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    await waitFor(() => {
      expect(expSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText('Elevated Risk (Class 1)')).toBeInTheDocument();
    });
  });
});
