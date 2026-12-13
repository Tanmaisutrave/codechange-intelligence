import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../../../App';
import * as healthService from '../../../services/healthService';
import * as metricsService from '../../../services/metricsService';
import * as predictionService from '../../../services/predictionService';
import * as repositoryService from '../../../services/repositoryService';
import { UserMenu } from '../UserMenu';

describe('Direct application access without GitHub OAuth', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(repositoryService, 'fetchRepositories').mockResolvedValue({
      repositories: [
        {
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
          earliest_commit_utc: null,
          latest_commit_utc: null,
          extraction_timestamp_utc: null,
          last_indexed_utc: null,
          indexing_error: null,
          domain_warning: null,
          mvp_scope_note: 'Primary reference corpus.',
        },
      ],
      total_count: 1,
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
      environment: 'test',
      app_alive: true,
      model_loaded: true,
      model_artifacts_available: true,
      storage_available: true,
      timestamp_utc: '2026-12-13T00:00:00Z',
    });
    vi.spyOn(metricsService, 'fetchModelMetrics').mockResolvedValue({
      repository_id: 'fastapi',
      selected_model_name: 'random_forest',
      selected_model_display_name: 'Random Forest',
      model_version: '0.1.0',
      selected_threshold: 0.7,
      trained_at_utc: '2026-12-07T00:00:00Z',
      feature_count: 68,
      probability_calibrated: false,
      splits: {
        train: {
          name: 'train',
          count: 4761,
          positive_count: 39,
          negative_count: 4722,
          positive_rate: 0.0082,
          start_timestamp_utc: '2018-12-05T00:00:00Z',
          end_timestamp_utc: '2023-01-01T00:00:00Z',
          warning: null,
        },
        validation: {
          name: 'validation',
          count: 1021,
          positive_count: 4,
          negative_count: 1017,
          positive_rate: 0.0039,
          start_timestamp_utc: '2023-01-01T00:00:00Z',
          end_timestamp_utc: '2024-06-01T00:00:00Z',
          warning: null,
        },
        test: {
          name: 'test',
          count: 1020,
          positive_count: 27,
          negative_count: 993,
          positive_rate: 0.0265,
          start_timestamp_utc: '2024-06-01T00:00:00Z',
          end_timestamp_utc: '2026-10-01T00:00:00Z',
          warning: null,
        },
      },
      unknown_excluded_count: 1390,
      models: [],
      confusion_matrices: {},
      global_feature_importance: [],
      limitations: [],
    });
    vi.spyOn(predictionService, 'fetchHistory').mockResolvedValue({
      repository_id: 'fastapi',
      total_count: 0,
      records: [],
      persistence_note: '',
    });
  });

  it('opens /app dashboard directly without redirecting to /login', async () => {
    window.history.pushState({}, '', '/app');
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Software Risk Analytics/i)).toBeInTheDocument();
    });
    expect(window.location.pathname).toBe('/app');
    expect(screen.queryByText(/Continue with GitHub/i)).not.toBeInTheDocument();
  });

  it('returns NotFoundPage on removed /login route', async () => {
    window.history.pushState({}, '', '/login');
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/404/i)).toBeInTheDocument();
    });
  });

  it('renders UserMenu without AuthProvider and opens workspace session menu', () => {
    render(
      <MemoryRouter>
        <UserMenu />
      </MemoryRouter>,
    );

    const button = screen.getByRole('button', { name: /Open user menu/i });
    expect(button).toHaveTextContent('EL');
    fireEvent.click(button);
    expect(screen.getByText('Engineering Lead')).toBeInTheDocument();
    expect(screen.getByText('demo-session · preview')).toBeInTheDocument();
  });
});
