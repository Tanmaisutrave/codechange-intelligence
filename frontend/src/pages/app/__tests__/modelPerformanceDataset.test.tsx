import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as healthService from '../../../services/healthService';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type { MetricsOverviewResponse } from '../../../types/api';
import { ModelInsightsPage } from '../ModelInsightsPage';

const MOCK_METRICS_PHASE2: MetricsOverviewResponse = {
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
      warning: 'validation split contains only 4 positive samples (< 10).',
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
      name: 'random_forest',
      display_name: 'Random Forest',
      status: 'trained',
      frozen_threshold: 0.7,
      validation_metrics: {
        pr_auc: 0.646382,
        roc_auc: 0.995084,
        precision: 0.666667,
        recall: 0.5,
        f1_score: 0.571429,
        accuracy: 0.997062,
        false_positive_rate: 0.000983,
        brier_score: 0.007209,
      },
      test_metrics: {
        pr_auc: 0.421891,
        roc_auc: 0.972064,
        precision: 0.666667,
        recall: 0.074074,
        f1_score: 0.133333,
        accuracy: 0.97451,
        false_positive_rate: 0.001007,
        brier_score: 0.024496,
      },
    },
  ],
  confusion_matrices: {
    random_forest: {
      frozen_threshold: 0.7,
      validation: { tn: 1016, fp: 1, fn: 2, tp: 2 },
      test: { tn: 992, fp: 1, fn: 25, tp: 2 },
    },
  },
  global_feature_importance: [],
  limitations: [
    'Trained solely on fastapi/fastapi commit history; do not claim cross-repository generalization.',
    'Validation split contains only 4 positive commits, creating threshold tuning variance despite 0.972 test ROC-AUC.',
    'Negative class labels (0) represent >= 180-day proxy negatives from Refined SZZ, not proof of defect absence.',
  ],
};

function renderPage() {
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

describe('ModelInsightsPage — Phase 2 Performance & Dataset Transparency', () => {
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
    vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({
      status: 'ok',
      app_name: 'CodeChange Intelligence API',
      version: '0.1.0',
      environment: 'development',
      model_loaded: true,
      timestamp_utc: '2026-12-18T17:00:00+00:00',
    });
  });

  it('renders "How Well Does the Model Perform?" with all 6 metric cards, split switching, and non-accuracy ROC-AUC notice', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS_PHASE2);

    renderPage();

    const perfSection = await screen.findByRole('region', {
      name: /How Well Does the Model Perform\?/i,
    });

    // Verify all 6 metric cards appear with live values
    const rocCard = within(perfSection).getByRole('article', { name: /ROC-AUC evaluation card/i });
    expect(within(rocCard).getByText('0.972')).toBeInTheDocument();
    expect(within(rocCard).getByText(/Held-Out Test Set \(1,020 commits\)/i)).toBeInTheDocument();
    expect(
      within(rocCard).getByText(
        /Measures how well the model ranks bug-prone commits above non-bug-prone commits/i,
      ),
    ).toBeInTheDocument();
    expect(within(rocCard).getByText(/never equivalent to classification accuracy/i)).toBeInTheDocument();

    const prCard = within(perfSection).getByRole('article', { name: /PR-AUC evaluation card/i });
    expect(within(prCard).getByText('0.422')).toBeInTheDocument();
    expect(within(prCard).getByText(/Validation PR-AUC: 0\.646/i)).toBeInTheDocument();

    const precCard = within(perfSection).getByRole('article', {
      name: /Precision evaluation card/i,
    });
    expect(within(precCard).getByText('0.667')).toBeInTheDocument();

    const recCard = within(perfSection).getByRole('article', { name: /Recall evaluation card/i });
    expect(within(recCard).getByText('0.074')).toBeInTheDocument();

    const f1Card = within(perfSection).getByRole('article', { name: /F1-Score evaluation card/i });
    expect(within(f1Card).getByText('0.133')).toBeInTheDocument();

    const cmCard = within(perfSection).getByRole('article', {
      name: /Confusion Matrix evaluation card/i,
    });
    expect(within(cmCard).getByText('992')).toBeInTheDocument();
    expect(within(cmCard).getByText('25')).toBeInTheDocument();

    // Expand detailed explanation inside PR-AUC card and verify all 3 beginner questions
    const prToggle = within(prCard).getByRole('button', {
      name: /Learn how to read this metric/i,
    });
    fireEvent.click(prToggle);
    expect(within(prCard).getByText(/What does this metric mean\?/i)).toBeInTheDocument();
    expect(within(prCard).getByText(/Why is this metric important\?/i)).toBeInTheDocument();
    expect(within(prCard).getByText(/How should I interpret this result\?/i)).toBeInTheDocument();

    // Switch to Validation Set and confirm live numbers update cleanly
    fireEvent.click(within(perfSection).getByRole('button', { name: /Validation Set/i }));
    expect(within(prCard).getByText('0.646')).toBeInTheDocument();
    expect(within(recCard).getByText('0.500')).toBeInTheDocument();
    expect(within(cmCard).getByText('1016')).toBeInTheDocument();
  });

  it('renders "What Data Was Used?" with exact split counts, imbalance distribution bars, and limitation impact explanations', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS_PHASE2);

    renderPage();

    const dataSection = await screen.findByRole('region', {
      name: /What Data Was Used\?/i,
    });

    // Top metadata summary
    expect(within(dataSection).getByText('fastapi commits')).toBeInTheDocument();
    expect(within(dataSection).getByText('2026-12-07 UTC')).toBeInTheDocument();
    expect(within(dataSection).getByText('6,802 commits')).toBeInTheDocument();
    expect(within(dataSection).getByText(/1,390 unknown excluded/i)).toBeInTheDocument();
    expect(within(dataSection).getByText('Chronological Split')).toBeInTheDocument();

    // Per-split exact counts
    const trainCard = within(dataSection).getByTestId('dataset-split-card-train');
    expect(trainCard).toHaveTextContent('4,761');
    expect(trainCard).toHaveTextContent('39');
    expect(trainCard).toHaveTextContent('4,722');

    const valCard = within(dataSection).getByTestId('dataset-split-card-validation');
    expect(valCard).toHaveTextContent('1,021');
    expect(valCard).toHaveTextContent('4');
    expect(valCard).toHaveTextContent('1,017');

    const testCard = within(dataSection).getByTestId('dataset-split-card-test');
    expect(testCard).toHaveTextContent('1,020');
    expect(testCard).toHaveTextContent('27');
    expect(testCard).toHaveTextContent('993');

    // Visual distribution & imbalance narrative
    expect(
      within(dataSection).getByRole('img', { name: /Training Set: 39 positive, 4722 negative/i }),
    ).toBeInTheDocument();
    expect(
      within(dataSection).getByText(
        /The dataset contains substantially more negative examples than positive examples\./i,
      ),
    ).toBeInTheDocument();

    // Dedicated Known Limitations section covers all core constraints cleanly without duplicating cards inside Dataset
    const limitsSection = screen.getByRole('region', {
      name: /What Should You Know About This Model\?/i,
    });
    expect(
      within(limitsSection).getByText(/The production model was trained on FastAPI commit history/i),
    ).toBeInTheDocument();
    expect(
      within(limitsSection).getByText(/They are not proof of bug absence/i),
    ).toBeInTheDocument();
  });

  it('handles missing evaluation metrics, missing split metadata, and API failure recovery safely', async () => {
    const spy = vi
      .spyOn(metricsService, 'fetchModelMetrics')
      .mockRejectedValueOnce(
        new ApiClientError('Evaluation reports unavailable', {
          kind: 'unavailable',
          code: 'model_metrics_unavailable',
          status: 503,
        }),
      )
      .mockResolvedValueOnce({
        ...MOCK_METRICS_PHASE2,
        models: [],
        splits: {},
        confusion_matrices: {},
        limitations: [],
      });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText(/Evaluation reports unavailable/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));

    await waitFor(() => {
      expect(spy).toHaveBeenCalledTimes(2);
      const perfSection = screen.getByRole('region', {
        name: /How Well Does the Model Perform\?/i,
      });
      expect(perfSection).toHaveTextContent(
        /Saved evaluation metrics for random_forest are unavailable in the backend response\./i,
      );
      expect(
        screen.getByText(/Dataset split counts and distribution metadata are unavailable/i),
      ).toBeInTheDocument();
    });
  });
});
