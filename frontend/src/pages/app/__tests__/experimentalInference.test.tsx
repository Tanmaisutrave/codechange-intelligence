import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import * as predictionService from '../../../services/predictionService';
import * as repositoryService from '../../../services/repositoryService';
import type { ExperimentalModelListResponse, ExperimentalPredictResponse } from '../../../types/api';
import { CommitIntelligencePage } from '../CommitIntelligencePage';

const MOCK_EXP_MODELS: ExperimentalModelListResponse = {
  available: true,
  auto_promote_experimental: false,
  production_default_model: 'random_forest',
  production_threshold: 0.7,
  supported_schemas: ['lang_agnostic_v1', 'lang_aware_v1'],
  parser_capabilities: {
    Python: { parser_name: 'python_stdlib_ast', available: true },
    JavaScript: { parser_name: 'node_rolldown_oxc_ast', available: true },
    TypeScript: { parser_name: 'node_rolldown_oxc_ast', available: true },
    Java: { parser_name: 'tree_sitter_java', available: true },
    Go: { parser_name: 'tree_sitter_go', available: true },
  },
  models: [
    {
      model_id: 'exp-p813-loro_java_gson-lang_agnostic_v1-random_forest',
      model_version: '0.1.0-exp',
      base_algorithm: 'random_forest',
      feature_schema_version: 'lang_agnostic_v1',
      supported_languages: ['Python', 'JavaScript', 'TypeScript', 'Java', 'Go'],
      training_repositories: ['fastapi', 'httpx', 'hono'],
      selected_threshold: 0.4,
      calibration_status: 'uncalibrated',
      artifact_sha256: 'abc123',
      experimental_status: 'experimental_opt_in',
      is_production_default: false,
    },
    {
      model_id: 'exp-p813-loro_go_echo-lang_aware_v1-random_forest',
      model_version: '0.1.0-exp',
      base_algorithm: 'random_forest',
      feature_schema_version: 'lang_aware_v1',
      supported_languages: ['Python', 'JavaScript', 'TypeScript', 'Java', 'Go'],
      training_repositories: ['fastapi', 'httpx', 'hono', 'gson'],
      selected_threshold: 0.45,
      calibration_status: 'uncalibrated',
      artifact_sha256: 'def456',
      experimental_status: 'experimental_opt_in',
      is_production_default: false,
    },
  ],
};

const MOCK_EXP_PRED: ExperimentalPredictResponse = {
  repository_id: 'echo',
  commit_sha: 'aabbccddeeff0011223344556677889900aabbcc',
  experimental_model_id: 'exp-p813-loro_go_echo-lang_aware_v1-random_forest',
  model_version: '0.1.0-exp',
  feature_schema_version: 'lang_aware_v1',
  predicted_risk_score: 0.62,
  risk_category: 'High',
  classification_result: 'defect_risk_elevated',
  predicted_class: 1,
  prediction_threshold: 0.45,
  calibration_status: 'uncalibrated',
  probability_calibrated: false,
  calibration_note: 'Uncalibrated tree-vote risk score; not a defect guarantee.',
  prediction_timestamp: '2026-12-08T15:00:00Z',
  language_composition: {
    total_files: 3,
    non_binary_files: 3,
    binary_files: 0,
    source_code_files: 2,
    docs_config_files: 1,
    unknown_files: 0,
    primary_language: 'Go',
    primary_source_language: 'Go',
    is_mixed_language: true,
    counts_by_language: { Go: 2, Markdown: 1 },
    proportions_by_language: { Go: 0.667, Markdown: 0.333 },
  },
  parser_coverage: {
    structural_parsing_enabled: true,
    parsed_files_count: 2,
    parse_error_files_count: 0,
    parser_unavailable_files_count: 0,
    unsupported_or_new_files_count: 1,
    structural_coverage_ratio: 0.6667,
    parser_capabilities: {},
  },
  missing_feature_count: 1,
  missing_features: ['changed_line_ratio'],
  unsupported_language_count: 0,
  feature_count_used: 93,
  artifact_checksum_sha256: 'def4567890abcdef',
  inadequate_feature_coverage: false,
  experimental_only: true,
  is_production_default: false,
  experimental_warning: 'Experimental opt-in prediction; production remains FastAPI RF @ 0.70.',
  quality_warnings: [],
  evaluation_context: {},
};

function renderCommitPage() {
  const outletCtx: WorkspaceOutletContext = {
    selectedRepo: {
      id: 'echo',
      name: 'echo',
      owner: 'labstack',
      branch: 'master',
      lastCommit: 'aabbccdd',
      lastCommitSummary: 'fix: router',
      filesTracked: 10,
      commitsIndexed: 1500,
      illustrativeRisk: 'Medium',
      illustrativeScore: 0.4,
      primaryLanguage: 'Go',
      recentActivity: [],
    },
    setSelectedRepo: vi.fn(),
    backendRepositories: [
      {
        repository_id: 'echo',
        full_name: 'labstack/echo',
        source_type: 'onboarded_https',
        is_baseline_corpus: false,
        indexing_status: 'ready',
        default_branch: 'master',
        head_sha: 'aabbccddeeff0011223344556677889900aabbcc',
        commits_count: 1500,
        issues_count: null,
        pull_requests_count: null,
        language: 'Go',
        license_spdx: 'MIT',
        earliest_commit_utc: null,
        latest_commit_utc: null,
        extraction_timestamp_utc: null,
        last_indexed_utc: null,
        indexing_error: null,
        git_repo_available: true,
        features_indexed: true,
        model_ready: true,
        domain_warning: null,
        mvp_scope_note: 'Onboarded external repo.',
      },
    ],
    reposLoading: false,
    reposError: null,
    refreshRepositories: vi.fn(),
  };

  return render(
    <MemoryRouter initialEntries={['/app/commits']}>
      <Routes>
        <Route element={<Outlet context={outletCtx} />}>
          <Route path="/app/commits" element={<CommitIntelligencePage />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('Experimental Multi-Language Inference UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'echo',
      total_commits: 1,
      returned_count: 1,
      commits: [
        {
          commit_sha: 'aabbccddeeff0011223344556677889900aabbcc',
          short_sha: 'aabbccdde',
          repository_id: 'echo',
          author_name: 'Gopher',
          timestamp_epoch: 1700000000,
          timestamp_utc: '2025-01-01T00:00:00Z',
          message_headline: 'fix: router middleware',
          files_changed: 3,
          additions: 12,
          deletions: 4,
          is_merge_commit: false,
          features_indexed: true,
        },
      ],
    });
  });

  it('filters models by compatible schema, runs opt-in prediction, and displays parser/language metadata', async () => {
    vi.spyOn(predictionService, 'fetchExperimentalModels').mockResolvedValue(MOCK_EXP_MODELS);
    const predSpy = vi
      .spyOn(predictionService, 'predictExperimentalCommit')
      .mockResolvedValue(MOCK_EXP_PRED);

    renderCommitPage();

    await waitFor(() => {
      expect(screen.getByLabelText('Feature Schema Version')).toBeInTheDocument();
      expect(screen.getByText(/fix: router middleware/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Experimental Only · Not Production/i)).toBeInTheDocument();
    expect(screen.getByText(/Prod Pinned: random_forest @ 0.70/i)).toBeInTheDocument();

    // Switch schema to lang_aware_v1 -> model selector updates to compatible model
    fireEvent.change(screen.getByLabelText('Feature Schema Version'), {
      target: { value: 'lang_aware_v1' },
    });
    const modelSelect = screen.getByLabelText(/Compatible Experimental Model/i) as HTMLSelectElement;
    expect(modelSelect.value).toBe('exp-p813-loro_go_echo-lang_aware_v1-random_forest');

    fireEvent.click(screen.getByRole('button', { name: /Run Experimental Predict/i }));

    await waitFor(() => {
      expect(screen.getByText('62.0%')).toBeInTheDocument();
    });
    expect(predSpy).toHaveBeenCalledWith({
      repositoryId: 'echo',
      commitSha: 'aabbccddeeff0011223344556677889900aabbcc',
      experimentalModelId: 'exp-p813-loro_go_echo-lang_aware_v1-random_forest',
      featureSchemaVersion: 'lang_aware_v1',
    });
    expect(screen.getByText(/Primary: Go \(Mixed\)/i)).toBeInTheDocument();
    expect(screen.getByText(/2 parsed · 0 errors/i)).toBeInTheDocument();
  });

  it('shows unavailable empty state when no experimental models are registered', async () => {
    vi.spyOn(predictionService, 'fetchExperimentalModels').mockResolvedValue({
      available: false,
      auto_promote_experimental: false,
      production_default_model: 'random_forest',
      production_threshold: 0.7,
      supported_schemas: ['lang_agnostic_v1', 'lang_aware_v1'],
      parser_capabilities: {},
      models: [],
      message: 'Registry empty.',
    });

    renderCommitPage();

    await waitFor(() => {
      expect(
        screen.getByText(/No experimental multi-language models registered/i),
      ).toBeInTheDocument();
    });
  });

  it('shows ErrorState cleanly if opt-in experimental prediction API fails', async () => {
    vi.spyOn(predictionService, 'fetchExperimentalModels').mockResolvedValue(MOCK_EXP_MODELS);
    vi.spyOn(predictionService, 'predictExperimentalCommit').mockRejectedValue(
      new Error('Checksum mismatch'),
    );

    renderCommitPage();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Run Experimental Predict/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Experimental Predict/i }));

    await waitFor(() => {
      expect(screen.getByText(/Checksum mismatch/i)).toBeInTheDocument();
    });
  });
});
