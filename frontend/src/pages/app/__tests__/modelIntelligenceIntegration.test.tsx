import { render, screen, waitFor, within } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { DemoRepository } from '../../../data/appShellData';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import * as healthService from '../../../services/healthService';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type { CommitExplanationResponse, MetricsOverviewResponse } from '../../../types/api';
import { ModelInsightsPage } from '../ModelInsightsPage';

const FASTAPI_SHA = '1111111111111111111111111111111111111111';
const HTTPX_SHA = '2222222222222222222222222222222222222222';

const FULL_METRICS: MetricsOverviewResponse = {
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
      std_shap: 0.01,
      min_shap: -0.02,
      max_shap: 0.1,
      positive_share: 0.7,
      negative_share: 0.3,
      mean_positive_impact: 0.06,
      mean_negative_impact: -0.02,
    },
  ],
  limitations: [
    'Trained solely on fastapi/fastapi commit history; do not claim cross-repository generalization.',
    'Validation split contains only 4 positive commits.',
    'Random Forest probabilities are uncalibrated tree vote proportions.',
    'Negative class labels represent >= 180-day proxy negatives, not proof of defect absence.',
  ],
};

function makeExplanation(sha: string, repoId: string): CommitExplanationResponse {
  return {
    commit_sha: sha,
    repository_id: repoId,
    predicted_risk_probability: 0.14,
    selected_threshold: 0.7,
    predicted_class: 0,
    model_name: 'random_forest',
    explainer_method: 'TreeExplainer',
    output_space: 'probability',
    base_value: 0.5,
    shap_values: { total_churn: -0.12 },
    feature_values: { total_churn: 8 },
    top_positive_contributors: [],
    top_negative_contributors: [
      {
        feature: 'total_churn',
        raw_value: 8,
        is_missing: false,
        base_shap: -0.12,
        missing_indicator_shap: 0,
        shap_value: -0.12,
        statement: 'Small code churn reduced the predicted risk score.',
      },
    ],
    explanation_summary: {
      headline: 'Low predicted risk.',
      positive_risk_statements: [],
      negative_risk_statements: ['Small code churn reduced the predicted risk score.'],
      disclaimer: 'SHAP explains model behavior, not causal proof of defect absence.',
    },
    additivity_check: {
      reconstructed_probability: 0.14,
      additivity_abs_error: 0.0,
      tolerance: 0.001,
      passed: true,
    },
  };
}

describe('ModelInsightsPage — Phase 4 Full Transparency Center Integration', () => {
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
    vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({
      status: 'ok',
      app_name: 'CodeChange Intelligence API',
      version: '0.1.0',
      environment: 'development',
      model_loaded: true,
      timestamp_utc: '2026-12-18T17:30:00+00:00',
    });
  });

  it('integrates all 6 coherent sections in order with section jump navigation and four Known Limitations pillars', async () => {
    const metricsSpy = vi
      .spyOn(metricsService, 'fetchModelMetrics')
      .mockResolvedValue(FULL_METRICS);
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 1,
      returned_count: 1,
      commits: [
        {
          commit_sha: FASTAPI_SHA,
          short_sha: FASTAPI_SHA.slice(0, 7),
          repository_id: 'fastapi',
          author_name: 'Dev One',
          timestamp_epoch: 1792584000,
          timestamp_utc: '2026-10-21T12:00:00+00:00',
          message_headline: 'fix: sample commit',
          files_changed: 1,
          additions: 4,
          deletions: 4,
          is_merge_commit: false,
          features_indexed: true,
        },
      ],
    });
    vi.spyOn(metricsService, 'fetchCommitExplanation').mockResolvedValue(
      makeExplanation(FASTAPI_SHA, 'fastapi'),
    );

    const ctx: WorkspaceOutletContext = {
      selectedRepo: {
        id: 'fastapi',
        name: 'fastapi',
        owner: 'fastapi',
        branch: 'master',
        lastCommit: FASTAPI_SHA.slice(0, 7),
        lastCommitSummary: 'fix: sample commit',
        filesTracked: 100,
        commitsIndexed: 8192,
        illustrativeRisk: 'Low',
        illustrativeScore: 0.14,
        primaryLanguage: 'Python',
        recentActivity: [],
      },
      setSelectedRepo: vi.fn(),
      backendRepositories: [],
      reposLoading: false,
      reposError: null,
      refreshRepositories: vi.fn(),
    };

    render(
      <MemoryRouter initialEntries={['/app/model-insights']}>
        <Routes>
          <Route element={<Outlet context={ctx} />}>
            <Route path="/app/model-insights" element={<ModelInsightsPage />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );

    // Quick-jump accessible navigation for all 6 sections
    const jumpNav = await screen.findByRole('navigation', {
      name: /Model Intelligence sections/i,
    });
    expect(within(jumpNav).getByRole('link', { name: '01 Active Model' })).toHaveAttribute(
      'href',
      '#active-model-heading',
    );
    expect(within(jumpNav).getByRole('link', { name: '06 Limitations' })).toHaveAttribute(
      'href',
      '#known-limitations-heading',
    );

    // Verify section ordering: 1 -> 2 -> 3 -> 4 -> 5 -> 6
    const h1to6 = [
      screen.getByRole('heading', { name: 'Your Active Model' }),
      screen.getByRole('heading', { name: 'How Well Does the Model Perform?' }),
      screen.getByRole('heading', { name: 'What Data Was Used?' }),
      screen.getByRole('heading', { name: 'Why Did the Model Make This Prediction?' }),
      screen.getByRole('heading', { name: 'Compare Machine Learning Models' }),
      screen.getByRole('heading', { name: 'What Should You Know About This Model?' }),
    ];
    for (let i = 0; i < h1to6.length - 1; i++) {
      expect(
        h1to6[i].compareDocumentPosition(h1to6[i + 1]) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }

    // Verify all 4 Known Limitations pillars + What it means / Why it matters / How to interpret results
    const limitsSection = screen.getByRole('region', {
      name: /What Should You Know About This Model\?/i,
    });
    expect(within(limitsSection).getByText('Training Data Limitations')).toBeInTheDocument();
    expect(within(limitsSection).getByText('Limited Validation Positives')).toBeInTheDocument();
    expect(within(limitsSection).getByText('Probability Calibration')).toBeInTheDocument();
    expect(within(limitsSection).getByText('Proxy-Negative Labels')).toBeInTheDocument();
    expect(within(limitsSection).getAllByText('What it means')).toHaveLength(4);
    expect(within(limitsSection).getAllByText('Why it matters')).toHaveLength(4);
    expect(within(limitsSection).getAllByText('How to interpret results')).toHaveLength(4);

    // Single metrics request on mount (no duplicate fetches)
    expect(metricsSpy).toHaveBeenCalledTimes(1);
  });

  it('clears stale commit SHA when workspace repository switches without re-querying old SHA against new repo', async () => {
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(FULL_METRICS);
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockImplementation(async (repoId) => {
      const sha = repoId === 'fastapi' ? FASTAPI_SHA : HTTPX_SHA;
      return {
        repository_id: repoId,
        total_commits: 1,
        returned_count: 1,
        commits: [
          {
            commit_sha: sha,
            short_sha: sha.slice(0, 7),
            repository_id: repoId,
            author_name: 'Dev',
            timestamp_epoch: 1792584000,
            timestamp_utc: '2026-10-21T12:00:00+00:00',
            message_headline: `${repoId} commit`,
            files_changed: 1,
            additions: 4,
            deletions: 4,
            is_merge_commit: false,
            features_indexed: true,
          },
        ],
      };
    });
    const expSpy = vi
      .spyOn(metricsService, 'fetchCommitExplanation')
      .mockImplementation(async (sha, repoId) => makeExplanation(sha, repoId ?? 'fastapi'));

    function SwitchHarness() {
      const [selectedRepo, setSelectedRepo] = useState<DemoRepository>({
        id: 'fastapi',
        name: 'fastapi',
        owner: 'fastapi',
        branch: 'master',
        lastCommit: FASTAPI_SHA.slice(0, 7),
        lastCommitSummary: 'initial',
        filesTracked: 100,
        commitsIndexed: 8192,
        illustrativeRisk: 'Low',
        illustrativeScore: 0.14,
        primaryLanguage: 'Python',
        recentActivity: [],
      });

      const ctx: WorkspaceOutletContext = {
        selectedRepo,
        setSelectedRepo,
        backendRepositories: [],
        reposLoading: false,
        reposError: null,
        refreshRepositories: vi.fn(),
      };

      return (
        <>
          <button
            type="button"
            onClick={() =>
              setSelectedRepo((prev) => ({
                ...prev,
                id: 'encode-httpx',
                name: 'httpx',
                owner: 'encode',
              }))
            }
          >
            Switch To Httpx
          </button>
          <Outlet context={ctx} />
        </>
      );
    }

    render(
      <MemoryRouter initialEntries={[`/app/model-insights?commit=${FASTAPI_SHA}`]}>
        <Routes>
          <Route element={<SwitchHarness />}>
            <Route path="/app/model-insights" element={<ModelInsightsPage />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(expSpy).toHaveBeenCalledWith(FASTAPI_SHA, 'fastapi');
    });

    expSpy.mockClear();
    screen.getByRole('button', { name: 'Switch To Httpx' }).click();

    await waitFor(() => {
      expect(expSpy).toHaveBeenCalledWith(HTTPX_SHA, 'encode-httpx');
    });
    expect(expSpy).not.toHaveBeenCalledWith(FASTAPI_SHA, 'encode-httpx');
  });
});
