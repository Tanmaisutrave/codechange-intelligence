import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as healthService from '../../../services/healthService';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type { HealthResponse, MetricsOverviewResponse } from '../../../types/api';
import { ModelInsightsPage } from '../ModelInsightsPage';

const MOCK_METRICS_FULL: MetricsOverviewResponse = {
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

const MOCK_HEALTH_READY: HealthResponse = {
  status: 'ok',
  app_name: 'CodeChange Intelligence API',
  version: '0.1.0',
  environment: 'development',
  app_alive: true,
  model_loaded: true,
  model_artifacts_available: true,
  storage_available: true,
  timestamp_utc: '2026-12-18T17:00:00+00:00',
};

function renderModelInsightsPage() {
  const outletCtx: WorkspaceOutletContext = {
    selectedRepo: {
      id: 'fastapi',
      name: 'fastapi',
      owner: 'fastapi',
      branch: 'master',
      lastCommit: '1111111',
      lastCommitSummary: 'fix: sample',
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

describe('ModelInsightsPage — Phase 1 Active Model Overview', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(metricsService, 'fetchCrossRepoEvaluation').mockResolvedValue({
      available: false,
      production_default_model: 'random_forest',
      auto_promote_experimental: false,
      within_repository_temporal: [],
    });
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
    vi.spyOn(healthService, 'fetchHealth').mockResolvedValue(MOCK_HEALTH_READY);
  });

  it('renders loading state while model metadata is pending', () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockImplementation(
      () => new Promise(() => undefined),
    );

    renderModelInsightsPage();

    expect(
      screen.getByText(/Loading saved ML model evaluation metrics & SHAP rankings/i),
    ).toBeInTheDocument();
  });

  it('renders "Your Active Model" with real backend metadata, plain-language overview, and responsive grid', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS_FULL);

    renderModelInsightsPage();

    const overviewSection = await screen.findByRole('region', {
      name: /Your Active Model/i,
    });

    expect(
      within(overviewSection).getByText(
        /CodeChange Intelligence uses a machine learning model to analyze software commit characteristics and estimate the likelihood of bug-related changes\./i,
      ),
    ).toBeInTheDocument();
    expect(
      within(overviewSection).getByText(
        /Random Forest combines predictions from multiple decision trees to make a final prediction\./i,
      ),
    ).toBeInTheDocument();
    expect(
      within(overviewSection).getByText(
        /The production model generates commit-level predictions evaluating an entire software change set—not individual file-level predictions\./i,
      ),
    ).toBeInTheDocument();

    // Verify all 8 metadata fields from actual backend metadata
    expect(within(overviewSection).getAllByText('Random Forest').length).toBeGreaterThanOrEqual(1);
    expect(
      within(overviewSection).getByText('Random Forest (Decision Tree Ensemble)'),
    ).toBeInTheDocument();
    expect(within(overviewSection).getByText('v0.1.0')).toBeInTheDocument();
    await waitFor(() => {
      expect(within(overviewSection).getAllByText(/Active · trained \(Loaded\)/i).length).toBeGreaterThan(
        0,
      );
    });
    expect(within(overviewSection).getByText('2026-12-07 UTC')).toBeInTheDocument();
    expect(within(overviewSection).getByText('68 features')).toBeInTheDocument();
    expect(within(overviewSection).getByText('0.70')).toBeInTheDocument();
    expect(
      within(overviewSection).getByText('Uncalibrated (tree-vote scores)'),
    ).toBeInTheDocument();

    // Verify responsive grid classes on metadata list
    const gridList = overviewSection.querySelector('dl');
    expect(gridList).toHaveClass('grid-cols-1', 'sm:grid-cols-2', 'lg:grid-cols-4');
  });

  it('expands "How does it work?" 6-step pipeline and technical term explanations interactively', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS_FULL);

    renderModelInsightsPage();

    await screen.findByRole('region', { name: /Your Active Model/i });

    // 1. Expandable "How does it work?" starts collapsed
    const howButton = screen.getByRole('button', { name: /How does it work\?/i });
    expect(howButton).toHaveAttribute('aria-expanded', 'false');
    expect(
      screen.queryByText(/A developer submits or selects a repository\./i),
    ).not.toBeInTheDocument();

    fireEvent.click(howButton);
    expect(howButton).toHaveAttribute('aria-expanded', 'true');
    expect(
      screen.getByText(/A developer submits or selects a repository\./i),
    ).toBeInTheDocument();
    expect(screen.getByText(/The application analyzes software commits\./i)).toBeInTheDocument();
    expect(
      screen.getByText(/Relevant code-change features are extracted\./i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/The trained ML model analyzes those features\./i),
    ).toBeInTheDocument();
    expect(screen.getByText(/The model produces a risk score\./i)).toBeInTheDocument();
    expect(
      screen.getByText(/The score is evaluated against the configured decision threshold\./i),
    ).toBeInTheDocument();

    // 2. Clicking an inline metadata tooltip button opens the technical terms glossary
    expect(
      screen.queryByRole('region', { name: /Technical term definitions/i }),
    ).not.toBeInTheDocument();

    const thresholdHelpBtn = screen.getByRole('button', {
      name: /Explain Decision Threshold:/i,
    });
    fireEvent.click(thresholdHelpBtn);

    const glossaryPanel = screen.getByRole('region', {
      name: /Technical term definitions/i,
    });
    expect(glossaryPanel).toBeInTheDocument();
    expect(
      within(glossaryPanel).getByText(
        /Features are measurable characteristics of a software change.*that the model uses to make a prediction\./i,
      ),
    ).toBeInTheDocument();
    expect(
      within(glossaryPanel).getByText(
        /The threshold is the configured cutoff used to convert a model score into a classification\./i,
      ),
    ).toBeInTheDocument();
    expect(
      within(glossaryPanel).getByText(
        /Calibration describes how closely predicted probabilities correspond to observed outcome frequencies\./i,
      ),
    ).toBeInTheDocument();
    expect(within(glossaryPanel).getByText('Production model')).toBeInTheDocument();
    expect(within(glossaryPanel).getByText('Model version')).toBeInTheDocument();
    expect(within(glossaryPanel).getByText('Random Forest')).toBeInTheDocument();
  });

  it('handles missing metadata safely without crashing and flags degraded status when model is not loaded', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue({
      ...MOCK_METRICS_FULL,
      selected_model_name: '',
      selected_model_display_name: '',
      model_version: '',
      trained_at_utc: '',
      feature_count: 0,
      selected_threshold: Number.NaN,
      models: [],
    });
    vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({
      ...MOCK_HEALTH_READY,
      status: 'degraded',
      model_loaded: false,
    });

    renderModelInsightsPage();

    const overviewSection = await screen.findByRole('region', {
      name: /Your Active Model/i,
    });
    await waitFor(() => {
      expect(within(overviewSection).getAllByText(/Degraded · Not Loaded/i).length).toBeGreaterThan(
        0,
      );
    });
    expect(within(overviewSection).getAllByText('Unavailable').length).toBeGreaterThanOrEqual(4);
  });

  it('renders API error state with Retry and recovers when metrics endpoint succeeds', async () => {
    const spy = vi
      .spyOn(metricsService, 'fetchModelMetrics')
      .mockRejectedValueOnce(
        new ApiClientError('Model metrics artifacts unavailable', {
          kind: 'unavailable',
          code: 'model_metrics_unavailable',
          status: 503,
        }),
      )
      .mockResolvedValueOnce(MOCK_METRICS_FULL);

    renderModelInsightsPage();

    await waitFor(() => {
      expect(
        screen.getByText(/Model metrics artifacts unavailable/i),
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));

    await waitFor(() => {
      expect(spy).toHaveBeenCalledTimes(2);
      expect(
        screen.getByRole('region', { name: /Your Active Model/i }),
      ).toBeInTheDocument();
    });
  });
});
