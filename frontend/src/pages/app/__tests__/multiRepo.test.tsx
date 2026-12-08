import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { DemoRepository } from '../../../data/appShellData';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import * as predictionService from '../../../services/predictionService';
import * as repositoryService from '../../../services/repositoryService';
import type { AnalyzeResponse, RepositorySummaryItem } from '../../../types/api';
import { CommitIntelligencePage } from '../CommitIntelligencePage';
import { RepositoriesPage } from '../RepositoriesPage';

const FASTAPI_REPO: RepositorySummaryItem = {
  repository_id: 'fastapi',
  full_name: 'fastapi/fastapi',
  display_name: 'fastapi/fastapi',
  source_type: 'baseline_corpus',
  is_baseline_corpus: true,
  indexing_status: 'ready',
  default_branch: 'master',
  head_sha: '1111111111111111111111111111111111111111',
  commits_count: 8192,
  issues_count: 3565,
  pull_requests_count: 6708,
  language: 'Python',
  license_spdx: 'MIT',
  git_repo_available: true,
  features_indexed: true,
  model_ready: true,
  earliest_commit_utc: '2018-12-05T06:56:50+00:00',
  latest_commit_utc: '2026-10-21T19:03:13+00:00',
  extraction_timestamp_utc: '2026-12-06T12:00:00+00:00',
  last_indexed_utc: '2026-12-06T12:00:00+00:00',
  indexing_error: null,
  domain_warning: null,
  mvp_scope_note: 'Primary reference corpus.',
};

const EXTERNAL_CLONING_REPO: RepositorySummaryItem = {
  repository_id: 'pallets-itsdangerous',
  full_name: 'pallets/itsdangerous',
  display_name: 'pallets/itsdangerous',
  repository_url: 'https://github.com/pallets/itsdangerous.git',
  source_type: 'onboarded_https',
  is_baseline_corpus: false,
  indexing_status: 'cloning',
  default_branch: null,
  head_sha: null,
  commits_count: 0,
  issues_count: null,
  pull_requests_count: null,
  language: null,
  license_spdx: null,
  git_repo_available: false,
  features_indexed: false,
  model_ready: false,
  earliest_commit_utc: null,
  latest_commit_utc: null,
  extraction_timestamp_utc: null,
  mvp_scope_note: 'External repository.',
};

const EXTERNAL_READY_REPO: RepositorySummaryItem = {
  ...EXTERNAL_CLONING_REPO,
  indexing_status: 'ready',
  default_branch: 'main',
  head_sha: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
  commits_count: 142,
  language: 'Python',
  git_repo_available: true,
  features_indexed: true,
  model_ready: true,
  last_indexed_utc: '2026-12-08T12:00:00+00:00',
  domain_warning:
    'Experimental cross-repository mode: model trained solely on fastapi/fastapi.',
};

const EXTERNAL_FAILED_REPO: RepositorySummaryItem = {
  ...EXTERNAL_CLONING_REPO,
  repository_id: 'bad-repo',
  full_name: 'bad/repo',
  indexing_status: 'failed',
  indexing_error: 'Repository clone timed out after 180s.',
};

function TestWorkspaceWrapper({
  initialRepos,
  initialSelectedId = 'fastapi',
  initialRoute = '/app/repositories',
  onRefreshSpy,
}: {
  initialRepos: RepositorySummaryItem[];
  initialSelectedId?: string;
  initialRoute?: string;
  onRefreshSpy?: () => void;
}) {
  const [selectedId, setSelectedId] = useState(initialSelectedId);
  const current =
    initialRepos.find((r) => r.repository_id === selectedId) ?? initialRepos[0];
  const shellRepo: DemoRepository = {
    id: current.repository_id,
    name: current.full_name.split('/')[1] ?? current.full_name,
    owner: current.full_name.split('/')[0] ?? current.repository_id,
    branch: current.default_branch ?? 'main',
    lastCommit: current.head_sha?.slice(0, 10) ?? '—',
    lastCommitSummary: current.mvp_scope_note,
    filesTracked: 0,
    commitsIndexed: current.commits_count,
    illustrativeRisk: 'Low',
    illustrativeScore: 0,
    primaryLanguage: current.language ?? 'Python',
    recentActivity: [],
  };

  return (
    <MemoryRouter initialEntries={[initialRoute]}>
      <Routes>
        <Route
          path="/app"
          element={
            <Outlet
              context={
                {
                  selectedRepo: shellRepo,
                  setSelectedRepo: (r) => setSelectedId(r.id),
                  backendRepositories: initialRepos,
                  reposLoading: false,
                  reposError: null,
                  refreshRepositories: onRefreshSpy ?? (() => undefined),
                } satisfies WorkspaceOutletContext
              }
            />
          }
        >
          <Route path="repositories" element={<RepositoriesPage />} />
          <Route path="commits" element={<CommitIntelligencePage />} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

describe('Multi-Repository UI & Validation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(predictionService, 'fetchExperimentalModels').mockResolvedValue({
      available: false,
      auto_promote_experimental: false,
      production_default_model: 'random_forest',
      production_threshold: 0.7,
      supported_schemas: ['lang_agnostic_v1', 'lang_aware_v1'],
      parser_capabilities: {},
      models: [],
    });
  });

  it('rejects invalid repository URLs before submitting to backend', async () => {
    const createSpy = vi.spyOn(repositoryService, 'createRepository');
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 1,
      returned_count: 1,
      commits: [
        {
          commit_sha: '1111111111111111111111111111111111111111',
          short_sha: '1111111111',
          repository_id: 'fastapi',
          author_name: 'Dev',
          timestamp_epoch: 1700000000,
          timestamp_utc: '2026-01-01T00:00:00Z',
          message_headline: 'feat: baseline',
          files_changed: 1,
          additions: 5,
          deletions: 1,
          is_merge_commit: false,
          features_indexed: true,
        },
      ],
    });

    render(<TestWorkspaceWrapper initialRepos={[FASTAPI_REPO]} />);

    const urlInput = screen.getByLabelText(/GitHub HTTPS URL/i);
    fireEvent.change(urlInput, { target: { value: 'http://127.0.0.1/private/repo' } });
    fireEvent.submit(urlInput.closest('form')!);

    expect(
      await screen.findByText(/Only HTTPS repository URLs are permitted/i),
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();
  });

  it('submits valid GitHub URL, renders indexing progress and failed clone state', async () => {
    const refreshSpy = vi.fn();
    vi.spyOn(repositoryService, 'createRepository').mockResolvedValue({
      repository: EXTERNAL_CLONING_REPO,
      status: {
        repository_id: EXTERNAL_CLONING_REPO.repository_id,
        full_name: EXTERNAL_CLONING_REPO.full_name,
        source_type: 'onboarded_https',
        indexing_status: 'pending',
        progress_stage: 'queued',
        default_branch: null,
        head_sha: null,
        commits_count: 0,
        features_indexed: false,
        model_ready: false,
        last_indexed_utc: null,
        error_message: null,
      },
      message: "Repository 'pallets/itsdangerous' accepted and queued.",
    });
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockResolvedValue({
      repository_id: 'fastapi',
      total_commits: 0,
      returned_count: 0,
      commits: [],
    });

    const { rerender } = render(
      <TestWorkspaceWrapper
        initialRepos={[FASTAPI_REPO, EXTERNAL_CLONING_REPO, EXTERNAL_FAILED_REPO]}
        onRefreshSpy={refreshSpy}
      />,
    );

    const urlInput = screen.getByLabelText(/GitHub HTTPS URL/i);
    fireEvent.change(urlInput, {
      target: { value: 'https://github.com/pallets/itsdangerous' },
    });
    fireEvent.submit(urlInput.closest('form')!);

    expect(
      await screen.findByText(/Repository 'pallets\/itsdangerous' accepted and queued/i),
    ).toBeInTheDocument();
    expect(refreshSpy).toHaveBeenCalled();

    // Switching to cloning repository shows live progress state
    fireEvent.click(screen.getByRole('button', { name: /pallets\/itsdangerous/i }));
    expect(
      await screen.findByText(/Repository is currently cloning/i),
    ).toBeInTheDocument();

    // Switching to failed repository displays sanitized failure message and Retry Index action
    fireEvent.click(screen.getByRole('button', { name: /bad\/repo/i }));
    expect(
      await screen.findByText(/Repository clone timed out after 180s/i),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry Index/i })).toBeInTheDocument();

    rerender(
      <TestWorkspaceWrapper
        key="ready-phase"
        initialRepos={[FASTAPI_REPO, EXTERNAL_READY_REPO]}
        initialSelectedId="pallets-itsdangerous"
      />,
    );
    expect(
      await screen.findByText(/Experimental cross-repository mode/i),
    ).toBeInTheDocument();
  });

  it('switches repositories, loads commits, runs prediction, and shows external warning', async () => {
    vi.spyOn(repositoryService, 'fetchRepositoryCommits').mockImplementation(
      async (repoId) => ({
        repository_id: repoId,
        total_commits: 1,
        returned_count: 1,
        commits: [
          {
            commit_sha:
              repoId === 'fastapi'
                ? '1111111111111111111111111111111111111111'
                : 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
            short_sha: repoId === 'fastapi' ? '1111111111' : 'aaaaaaaaaa',
            repository_id: repoId,
            author_name: repoId === 'fastapi' ? 'FastAuthor' : 'ExtAuthor',
            timestamp_epoch: 1700000000,
            timestamp_utc: '2026-01-01T00:00:00Z',
            message_headline:
              repoId === 'fastapi' ? 'fastapi commit' : 'external commit headline',
            files_changed: 2,
            additions: 12,
            deletions: 3,
            is_merge_commit: false,
            features_indexed: true,
          },
        ],
      }),
    );

    const mockAnalyze: AnalyzeResponse = {
      repository: EXTERNAL_READY_REPO,
      analyzed_commit: {
        commit_sha: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        short_sha: 'aaaaaaaaaa',
        author_name: 'ExtAuthor',
        timestamp_utc: '2026-01-01T00:00:00Z',
        message_headline: 'external commit headline',
        files_changed: 1,
        additions: 12,
        deletions: 3,
        parent_count: 1,
      },
      prediction: {
        commit_sha: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        repository_id: 'pallets-itsdangerous',
        risk_probability: 0.42,
        risk_category: 'Medium',
        classification_result: 'below_threshold',
        predicted_class: 0,
        model_name: 'random_forest',
        model_version: '0.1.0',
        threshold_used: 0.7,
        probability_calibrated: false,
        calibration_note: 'Uncalibrated RF probabilities.',
        prediction_timestamp: '2026-12-08T12:00:00Z',
        feature_validation_status: 'valid_with_nullable_features',
        feature_count_used: 68,
        missing_feature_count: 9,
        missing_features: ['ast_function_count_sum'],
        inference_source: 'indexed_point_in_time_features',
        is_external_repository: true,
        model_domain_status: 'experimental_cross_repository',
        domain_warning:
          'Experimental cross-repository mode: model trained solely on fastapi/fastapi.',
        feature_availability_note:
          'Commit has 0 analyzed pre-commit Python files; AST complexity features remain null.',
      },
      changed_files: [
        {
          path: 'README.md',
          previous_path: null,
          status: 'modified',
          additions: 12,
          deletions: 3,
          is_binary: false,
          scope_note: 'Commit-level diff contributor.',
        },
      ],
      file_risk_model_supported: false,
      file_risk_limitation: 'Commit-level only.',
      explanation_available: true,
      explanation_endpoint:
        '/api/v1/explanations/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa?repo_id=pallets-itsdangerous',
    };
    vi.spyOn(predictionService, 'analyzeCommit').mockResolvedValue(mockAnalyze);

    render(
      <TestWorkspaceWrapper
        initialRepos={[FASTAPI_REPO, EXTERNAL_READY_REPO]}
        initialSelectedId="pallets-itsdangerous"
        initialRoute="/app/commits"
      />,
    );

    expect(await screen.findByText('external commit headline')).toBeInTheDocument();
    expect(
      screen.getByText(/Experimental cross-repository mode: model trained solely/i),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /external commit headline/i }));

    await waitFor(() => {
      expect(screen.getByText('42.0%')).toBeInTheDocument();
    });
    expect(screen.getByText(/Domain Validity Warning:/i)).toBeInTheDocument();
    expect(screen.getByText(/0 analyzed pre-commit Python files/i)).toBeInTheDocument();
    expect(screen.getByText('README.md')).toBeInTheDocument();
  });
});
