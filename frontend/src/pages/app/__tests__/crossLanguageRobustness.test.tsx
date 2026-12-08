import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import * as metricsService from '../../../services/metricsService';
import * as repositoryService from '../../../services/repositoryService';
import type {
  CrossLanguageEvaluationResponse,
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
  splits: {},
  unknown_excluded_count: 1390,
  models: [],
  confusion_matrices: {},
  global_feature_importance: [],
  limitations: ['Baseline FastAPI only.'],
};

const MOCK_CROSS_LANG_OK: CrossLanguageEvaluationResponse = {
  available: true,
  production_default_model: 'random_forest',
  production_threshold: 0.7,
  auto_promote_experimental: false,
  supported_languages: ['Python', 'JavaScript', 'TypeScript', 'Java', 'Go'],
  parser_capabilities: {
    Python: { parser_name: 'python_stdlib_ast', available: true },
    TypeScript: { parser_name: 'node_rolldown_oxc_ast', available: true },
    Go: { parser_name: 'go_optional_adapter', available: false },
  },
  feature_schemas: {
    baseline_v1_68: { feature_count: 68, description: 'Original Python-AST baseline' },
    lang_agnostic_v1: { feature_count: 73, description: 'Language-agnostic diff & history' },
    lang_aware_v1: { feature_count: 93, description: 'Unified Python/JS/TS structural AST' },
  },
  dataset_summary: [
    {
      repository_id: 'hono',
      total_commits: 3033,
      positive_count: 184,
      negative_count: 1780,
      unknown_count: 1069,
      eligible_count: 1964,
      positive_prevalence: 0.0937,
      commits_with_structural_parse: 2096,
      commits_with_parse_errors: 13,
      commits_with_parser_unavailable: 0,
      structural_commit_coverage_ratio: 0.6911,
      primary_language_counts: { TypeScript: 2600 },
    },
  ],
  missing_feature_ablation: {
    source_repository: 'fastapi',
    classifier: 'random_forest',
    variants_tested: ['A_baseline_v1_68', 'C_lang_aware_v1'],
    evaluations: [
      {
        variant: 'A_baseline_v1_68',
        task_name: 'ablation_A_baseline_v1_68_fastapi_to_hono',
        schema_id: 'baseline_v1_68',
        feature_count: 68,
        model_name: 'random_forest',
        add_missing_indicator: true,
        imputation_strategy: 'training_median',
        training_repositories: ['fastapi'],
        target_repository: 'hono',
        target_language: 'TypeScript',
        frozen_threshold: 0.7,
        target_positive_count: 184,
        target_eligible_count: 1964,
        target_prevalence: 0.0937,
        test_mean_missing_rate: 0.145,
        metrics: {
          pr_auc: 0.172,
          roc_auc: 0.668,
          precision: 0,
          recall: 0,
          f1_score: 0,
          f05_score: 0,
          accuracy: 0.906,
          false_positive_rate: 0,
          brier_score: 0.0917,
        },
        prediction_distribution: {
          mean_prob: 0.005,
          median_prob: 0,
          std_prob: 0.02,
          p90_prob: 0.01,
          max_prob: 0.24,
          positive_prediction_rate: 0,
          predicted_positive_count: 0,
        },
      },
      {
        variant: 'C_lang_aware_v1',
        task_name: 'ablation_C_lang_aware_v1_fastapi_to_hono',
        schema_id: 'lang_aware_v1',
        feature_count: 93,
        model_name: 'random_forest',
        add_missing_indicator: true,
        imputation_strategy: 'training_median',
        training_repositories: ['fastapi'],
        target_repository: 'hono',
        target_language: 'TypeScript',
        frozen_threshold: 0.55,
        target_positive_count: 184,
        target_eligible_count: 1964,
        target_prevalence: 0.0937,
        test_mean_missing_rate: 0.04,
        metrics: {
          pr_auc: 0.245,
          roc_auc: 0.742,
          precision: 0.21,
          recall: 0.42,
          f1_score: 0.28,
          f05_score: 0.23,
          accuracy: 0.85,
          false_positive_rate: 0.12,
          brier_score: 0.088,
        },
        prediction_distribution: {
          mean_prob: 0.22,
          median_prob: 0.18,
          std_prob: 0.14,
          p90_prob: 0.58,
          max_prob: 0.89,
          positive_prediction_rate: 0.18,
          predicted_positive_count: 350,
        },
      },
    ],
  },
  cross_language_transfer_and_loro: {
    evaluations: [
      {
        direction: 'py_fastapi_to_ts_hono',
        task_name: 'py_fastapi_to_ts_hono',
        schema_id: 'lang_aware_v1',
        feature_count: 93,
        model_name: 'random_forest',
        add_missing_indicator: true,
        imputation_strategy: 'training_median',
        training_repositories: ['fastapi'],
        target_repository: 'hono',
        target_language: 'TypeScript',
        frozen_threshold: 0.55,
        target_positive_count: 184,
        target_eligible_count: 1964,
        target_prevalence: 0.0937,
        test_mean_missing_rate: 0.04,
        metrics: {
          pr_auc: 0.245,
          roc_auc: 0.742,
          precision: 0.21,
          recall: 0.42,
          f1_score: 0.28,
          f05_score: 0.23,
          accuracy: 0.85,
          false_positive_rate: 0.12,
          brier_score: 0.088,
        },
        prediction_distribution: {
          mean_prob: 0.22,
          median_prob: 0.18,
          std_prob: 0.14,
          p90_prob: 0.58,
          max_prob: 0.89,
          positive_prediction_rate: 0.18,
          predicted_positive_count: 350,
        },
      },
      {
        direction: 'diagnostic_fastapi_to_click',
        task_name: 'diagnostic_fastapi_to_click',
        schema_id: 'lang_agnostic_v1',
        feature_count: 73,
        model_name: 'random_forest',
        add_missing_indicator: true,
        imputation_strategy: 'training_median',
        training_repositories: ['fastapi'],
        target_repository: 'click',
        target_language: 'Python',
        frozen_threshold: 0.5,
        target_positive_count: 2,
        target_eligible_count: 2669,
        target_prevalence: 0.0007,
        test_mean_missing_rate: 0.02,
        diagnostic_only: true,
        diagnostic_note: 'Diagnostic only: pallets/click contains only 2 SZZ positives (< 10).',
        metrics: {
          pr_auc: 0.04,
          roc_auc: 0.85,
          precision: 0.01,
          recall: 0.5,
          f1_score: 0.02,
          f05_score: 0.01,
          accuracy: 0.98,
          false_positive_rate: 0.02,
          brier_score: 0.02,
        },
        prediction_distribution: {
          mean_prob: 0.08,
          median_prob: 0.05,
          std_prob: 0.09,
          p90_prob: 0.2,
          max_prob: 0.65,
          positive_prediction_rate: 0.02,
          predicted_positive_count: 50,
        },
      },
    ],
  },
  per_language_summary: {
    Python: [
      {
        direction: 'ts_hono_to_py_fastapi',
        schema_id: 'lang_aware_v1',
        target_repository: 'fastapi',
        pr_auc: 0.15,
        roc_auc: 0.82,
        recall: 0.4,
        precision: 0.12,
        brier_score: 0.08,
        positive_prediction_rate: 0.1,
        mean_prob: 0.19,
      },
    ],
    TypeScript: [
      {
        direction: 'py_fastapi_to_ts_hono',
        schema_id: 'lang_aware_v1',
        target_repository: 'hono',
        pr_auc: 0.245,
        roc_auc: 0.742,
        recall: 0.42,
        precision: 0.21,
        brier_score: 0.088,
        positive_prediction_rate: 0.18,
        mean_prob: 0.22,
      },
    ],
  },
  shap_stability: {
    disclaimer: 'Experimental SHAP reflects tree attributions only.',
    schemas: {
      lang_aware_v1: {
        explainer_method: 'TreeExplainer',
        per_repository: {
          hono: {
            language: 'TypeScript',
            missingness_indicator_abs_share: 0.045,
            group_importance_share: { commit: 0.35, structural: 0.3 },
            top10_features: [],
          },
        },
        comparisons_vs_fastapi: [
          {
            repository_id: 'hono',
            target_language: 'TypeScript',
            spearman_rank_correlation: 0.812,
            top10_overlap_count: 7,
          },
        ],
      },
    },
  },
  experimental_registry: {
    schema_version: '1.0',
    production_default_model: 'random_forest',
    auto_promote_experimental: false,
    notes: [],
    models: [
      {
        model_id: 'exp-p812-py_fastapi_to_ts_hono-lang_aware_v1-random_forest',
        base_algorithm: 'random_forest',
        training_repositories: ['fastapi'],
        validation_strategy: 'phase_8_12_cross_language',
        selected_threshold: 0.55,
        calibration_status: 'uncalibrated',
        is_production_default: false,
        evaluation_metrics: { pr_auc: 0.245 },
      },
    ],
  },
  baseline_integrity: { all_baseline_sha256_preserved: true },
};

function renderInsightsPage() {
  const outletCtx: WorkspaceOutletContext = {
    selectedRepo: {
      id: 'fastapi',
      name: 'fastapi',
      owner: 'fastapi',
      branch: 'master',
      lastCommit: '1111111',
      lastCommitSummary: 'fix: test',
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

describe('ModelInsightsPage Cross-Language Robustness', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue(MOCK_METRICS);
    vi.spyOn(metricsService, 'fetchCrossRepoEvaluation').mockResolvedValue({
      available: false,
      production_default_model: 'random_forest',
      auto_promote_experimental: false,
      within_repository_temporal: [],
    });
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 0,
      returned_count: 0,
      commits: [],
    });
  });

  it('renders cross-language schemas, parser coverage, ablations, per-language summary, and badges', async () => {
    vi.spyOn(metricsService, 'fetchCrossLanguageEvaluation').mockResolvedValue(
      MOCK_CROSS_LANG_OK,
    );

    renderInsightsPage();

    await waitFor(() => {
      expect(screen.getByText('Cross-Language Robustness')).toBeInTheDocument();
    });
    expect(screen.getByText(/Production Model: random_forest \(0.70\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Experimental Only · Auto-Promote Off/i)).toBeInTheDocument();
    expect(screen.getByText(/SHA-256 Verified/i)).toBeInTheDocument();
    expect(screen.getByText('A_baseline_v1_68')).toBeInTheDocument();
    expect(screen.getByText('C_lang_aware_v1')).toBeInTheDocument();
    expect(screen.getByText(/pallets\/click contains only 2 SZZ positives/i)).toBeInTheDocument();
    expect(screen.getByText(/Hono missingness-indicator SHAP share/i)).toBeInTheDocument();
    expect(
      screen.getByText('exp-p812-py_fastapi_to_ts_hono-lang_aware_v1-random_forest'),
    ).toBeInTheDocument();
  });

  it('handles unavailable or rejected API gracefully with honest empty state', async () => {
    vi.spyOn(metricsService, 'fetchCrossLanguageEvaluation').mockRejectedValue(
      new Error('Network offline'),
    );

    renderInsightsPage();

    await waitFor(() => {
      expect(
        screen.getByText(/Cross-language robustness artifacts unavailable/i),
      ).toBeInTheDocument();
    });
  });
});
