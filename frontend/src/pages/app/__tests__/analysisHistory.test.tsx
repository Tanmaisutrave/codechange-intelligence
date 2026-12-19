import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEMO_REPOSITORIES, type DemoRepository } from '../../../data/appShellData';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as predictionService from '../../../services/predictionService';
import type {
  HistoryListResponse,
  HistoryQueryParams,
  HistoryRecordItem,
  RepositorySummaryItem,
} from '../../../types/api';
import { AnalysisHistoryPage } from '../AnalysisHistoryPage';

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
  mvp_scope_note: 'Baseline corpus',
};

const EXTERNAL_REPO: RepositorySummaryItem = {
  ...FASTAPI_REPO,
  repository_id: 'encode-httpx',
  full_name: 'encode/httpx',
  display_name: 'encode/httpx',
  source_type: 'onboarded_https',
  is_baseline_corpus: false,
  commits_count: 250,
  mvp_scope_note: 'External repo',
};

const SAMPLE_RECORDS: HistoryRecordItem[] = [
  {
    analysis_id: 'anl-run-001',
    repository_id: 'fastapi',
    repository_name: 'fastapi/fastapi',
    commit_sha: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
    short_sha: 'aaaaaaaaaa',
    commit_timestamp_utc: '2026-12-18T10:00:00+00:00',
    author_name: 'Tiangolo',
    message_headline: 'fix: prevent race condition in dependency lifespan teardown for streaming responses',
    risk_probability: 0.824,
    risk_category: 'High',
    predicted_class: 1,
    threshold_used: 0.7,
    model_name: 'random_forest',
    model_version: '0.1.0',
    probability_calibrated: false,
    explanation_available: true,
    analyzed_at_utc: '2026-12-19T12:00:00+00:00',
    analysis_source: 'analyze',
    prediction_status: 'succeeded',
    is_external_repository: false,
    model_domain_status: 'in_domain_baseline',
  },
  {
    analysis_id: 'anl-run-002',
    repository_id: 'fastapi',
    repository_name: 'fastapi/fastapi',
    commit_sha: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
    short_sha: 'aaaaaaaaaa',
    commit_timestamp_utc: '2026-12-18T10:00:00+00:00',
    author_name: 'Tiangolo',
    message_headline: 'fix: prevent race condition in dependency lifespan teardown for streaming responses',
    risk_probability: 0.824,
    risk_category: 'High',
    predicted_class: 1,
    threshold_used: 0.7,
    model_name: 'random_forest',
    model_version: '0.1.0',
    probability_calibrated: false,
    explanation_available: true,
    analyzed_at_utc: '2026-12-19T11:30:00+00:00',
    analysis_source: 'predict',
    prediction_status: 'succeeded',
    is_external_repository: false,
    model_domain_status: 'in_domain_baseline',
  },
  {
    analysis_id: 'anl-run-003',
    repository_id: 'encode-httpx',
    repository_name: 'encode/httpx',
    commit_sha: 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
    short_sha: 'bbbbbbbbbb',
    commit_timestamp_utc: '2026-12-17T08:00:00+00:00',
    author_name: 'Tom Christie',
    message_headline: 'perf: reuse connection pool lock across retries',
    risk_probability: 0.48,
    risk_category: 'Medium',
    predicted_class: 0,
    threshold_used: 0.7,
    model_name: 'random_forest',
    model_version: '0.1.0',
    probability_calibrated: false,
    explanation_available: false,
    analyzed_at_utc: '2026-12-19T09:00:00+00:00',
    analysis_source: 'analyze',
    prediction_status: 'succeeded',
    is_external_repository: true,
    model_domain_status: 'experimental_cross_repository',
  },
  {
    analysis_id: 'anl-run-004',
    repository_id: 'archived-repo',
    repository_name: 'legacy/archived-repo',
    commit_sha: 'cccccccccccccccccccccccccccccccccccccccc',
    short_sha: 'cccccccccc',
    commit_timestamp_utc: '2026-12-10T08:00:00+00:00',
    author_name: 'Maintainer',
    message_headline: 'docs: add changelog notes',
    risk_probability: 0.14,
    risk_category: 'Low',
    predicted_class: 0,
    threshold_used: 0.7,
    model_name: 'xgboost_exp',
    model_version: '0.2.0',
    probability_calibrated: false,
    explanation_available: true,
    analyzed_at_utc: '2026-12-18T14:00:00+00:00',
    analysis_source: 'unknown',
    prediction_status: 'succeeded',
    is_external_repository: true,
    model_domain_status: 'experimental_cross_repository',
  },
];

function buildResponse(
  records: HistoryRecordItem[],
  params: HistoryQueryParams = {},
): HistoryListResponse {
  let filtered = [...records];
  if (params.repositoryId) {
    filtered = filtered.filter((r) => r.repository_id === params.repositoryId);
  }
  if (params.riskTier === 'HIGH') {
    filtered = filtered.filter(
      (r) => r.risk_category === 'High' || r.risk_category === 'Critical',
    );
  } else if (params.riskTier === 'CRITICAL') {
    filtered = filtered.filter((r) => r.risk_category === 'Critical');
  } else if (params.riskTier === 'MEDIUM') {
    filtered = filtered.filter((r) => r.risk_category === 'Medium');
  } else if (params.riskTier === 'LOW') {
    filtered = filtered.filter((r) => r.risk_category === 'Low');
  }
  if (params.modelName) {
    filtered = filtered.filter((r) => r.model_name === params.modelName);
  }
  if (params.analysisSource) {
    filtered = filtered.filter((r) => r.analysis_source === params.analysisSource);
  }
  if (params.search) {
    const q = params.search.toLowerCase();
    filtered = filtered.filter(
      (r) =>
        (r.repository_name ?? r.repository_id).toLowerCase().includes(q) ||
        r.commit_sha.toLowerCase().includes(q) ||
        r.message_headline.toLowerCase().includes(q) ||
        r.model_name.toLowerCase().includes(q),
    );
  }

  const page = params.page ?? 1;
  const pageSize = params.pageSize ?? 25;
  const start = (page - 1) * pageSize;
  const pageSlice = filtered.slice(start, start + pageSize);
  const totalPages = filtered.length > 0 ? Math.ceil(filtered.length / pageSize) : 0;

  return {
    repository_id: params.repositoryId ?? null,
    total_count: filtered.length,
    returned_count: pageSlice.length,
    limit: pageSize,
    offset: start,
    page,
    page_size: pageSize,
    total_pages: totalPages,
    has_more: start + pageSlice.length < filtered.length,
    has_next_page: start + pageSlice.length < filtered.length,
    has_previous_page: page > 1 && totalPages > 0,
    records: pageSlice,
    summary: {
      total_records: filtered.length,
      high_risk_count: filtered.filter(
        (r) => r.risk_category === 'High' || r.risk_category === 'Critical',
      ).length,
      critical_risk_count: filtered.filter((r) => r.risk_category === 'Critical').length,
      medium_risk_count: filtered.filter((r) => r.risk_category === 'Medium').length,
      low_risk_count: filtered.filter((r) => r.risk_category === 'Low').length,
      distinct_repositories: new Set(filtered.map((r) => r.repository_id)).size,
      distinct_commits: new Set(filtered.map((r) => r.commit_sha.toLowerCase())).size,
      scope:
        params.repositoryId ||
        params.riskTier ||
        params.search ||
        params.modelName ||
        params.analysisSource
          ? 'filtered'
          : 'all',
    },
    persistence_note: 'Records reflect actual backend runs.',
  };
}

function renderHistoryPage(repos: RepositorySummaryItem[] = [FASTAPI_REPO, EXTERNAL_REPO]) {
  function Wrapper() {
    const [selectedRepo, setSelectedRepo] = useState<DemoRepository>(DEMO_REPOSITORIES[0]);
    const ctx: WorkspaceOutletContext = {
      selectedRepo,
      setSelectedRepo,
      backendRepositories: repos,
      reposLoading: false,
      reposError: null,
      refreshRepositories: vi.fn(),
    };
    return <Outlet context={ctx} />;
  }

  return render(
    <MemoryRouter initialEntries={['/app/history']}>
      <Routes>
        <Route element={<Wrapper />}>
          <Route path="/app/history" element={<AnalysisHistoryPage />} />
          <Route path="/app/commits" element={<div>Commit Page Mock</div>} />
          <Route path="/app/model-insights" element={<div>Model Insights SHAP Page Mock</div>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('AnalysisHistoryPage Audit Center', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('renders summary cards, repeat-commit indicators, table rows, and conditional actions', async () => {
    const spy = vi
      .spyOn(predictionService, 'fetchHistory')
      .mockImplementation(async (arg) =>
        buildResponse(SAMPLE_RECORDS, typeof arg === 'object' ? arg : {}),
      );

    renderHistoryPage();

    await waitFor(() => {
      expect(screen.getByText('Analysis History')).toBeInTheDocument();
    });

    // Summary strip values reflect backend summary (4 records across 3 repos, 3 unique commits)
    const summaryRegion = screen.getByLabelText('Analysis history summary');
    expect(summaryRegion).toHaveTextContent('Total Analyses4');
    expect(summaryRegion).toHaveTextContent('High Risk2');
    expect(summaryRegion).toHaveTextContent('Medium Risk1');
    expect(summaryRegion).toHaveTextContent('Low Risk1');
    expect(summaryRegion).toHaveTextContent('Repositories Analyzed3');
    expect(summaryRegion).toHaveTextContent('3 unique commit SHA(s)');

    // Repeat commit analyses preserved (both anl-run-001 and anl-run-002 present with 2x badge)
    expect(screen.getByText('anl-run-001')).toBeInTheDocument();
    expect(screen.getByText('anl-run-002')).toBeInTheDocument();
    expect(screen.getAllByText('2x on commit').length).toBeGreaterThanOrEqual(2);

    // Conditional actions:
    // fastapi records (2) -> Commit + SHAP; encode-httpx (explanation_available=false) -> Commit only;
    // archived-repo (unavailable) -> Repo unavailable badge, no Commit/SHAP links.
    const commitLinks = screen
      .getAllByRole('link', { name: /Commit/i })
      .map((el) => el.getAttribute('href'));
    const shapLinks = screen
      .getAllByRole('link', { name: /SHAP/i })
      .map((el) => el.getAttribute('href'));
    expect(commitLinks.some((href) => href?.includes('aaaa'))).toBe(true);
    expect(shapLinks.some((href) => href?.includes('bbbb'))).toBe(false);
    expect(screen.getAllByText('Repo unavailable').length).toBeGreaterThanOrEqual(1);
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('supports clickable summary risk cards, repository/model filters, sorting, and search', async () => {
    const spy = vi
      .spyOn(predictionService, 'fetchHistory')
      .mockImplementation(async (arg) =>
        buildResponse(SAMPLE_RECORDS, typeof arg === 'object' ? arg : {}),
      );

    renderHistoryPage();

    await waitFor(() => {
      expect(screen.getByText('anl-run-001')).toBeInTheDocument();
    });

    // Click High Risk summary card -> filters riskTier=HIGH
    fireEvent.click(screen.getByRole('button', { name: /High Risk/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({ riskTier: 'HIGH', page: 1 }),
      );
    });
    expect(screen.queryByText('anl-run-003')).not.toBeInTheDocument();

    // Repository filter + sort_by + sort_order
    fireEvent.change(screen.getByLabelText('Filter by repository'), {
      target: { value: 'encode-httpx' },
    });
    fireEvent.change(screen.getByLabelText('Sort history by'), {
      target: { value: 'risk_probability' },
    });
    fireEvent.click(screen.getByLabelText(/Sort direction:/i));

    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({
          riskTier: 'HIGH',
          repositoryId: 'encode-httpx',
          sortBy: 'risk_probability',
          sortOrder: 'asc',
          page: 1,
        }),
      );
    });

    // Clear all filters restores unfiltered scope
    fireEvent.click(screen.getByRole('button', { name: /Clear Filters/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({
          riskTier: undefined,
          repositoryId: undefined,
          sortBy: 'analyzed_at_utc',
          sortOrder: 'desc',
          page: 1,
        }),
      );
    });

    // Search submits on Enter immediately
    const searchInput = screen.getByLabelText('Search history records');
    fireEvent.change(searchInput, { target: { value: 'keepalive' } });
    fireEvent.keyDown(searchInput, { key: 'Enter' });

    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({ search: 'keepalive', page: 1 }),
      );
      expect(screen.getByText('anl-run-003')).toBeInTheDocument();
    });
  });

  it('paginates across pages while preserving active filters and updates page size', async () => {
    const manyRecords: HistoryRecordItem[] = Array.from({ length: 15 }, (_, idx) => ({
      ...SAMPLE_RECORDS[0],
      analysis_id: `anl-page-${String(idx + 1).padStart(3, '0')}`,
      commit_sha: `${(idx + 1).toString(16).padStart(40, '0')}`,
      short_sha: `${(idx + 1).toString(16).padStart(40, '0')}`.slice(0, 10),
    }));

    const spy = vi
      .spyOn(predictionService, 'fetchHistory')
      .mockImplementation(async (arg) =>
        buildResponse(manyRecords, typeof arg === 'object' ? arg : {}),
      );

    renderHistoryPage();

    await waitFor(() => {
      expect(screen.getByText('anl-page-001')).toBeInTheDocument();
    });

    // Switch page size to 10/page -> shows page 1 of 2
    fireEvent.change(screen.getByLabelText('Records per page'), {
      target: { value: '10' },
    });

    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({ page: 1, pageSize: 10 }),
      );
    });
    expect(screen.getByText(/Page 1 of 2/i)).toBeInTheDocument();

    // Go to Next page -> shows page 2 with records 11..15
    fireEvent.click(screen.getByRole('button', { name: /Next/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(
        expect.objectContaining({ page: 2, pageSize: 10 }),
      );
    });
    expect(screen.getByText(/Page 2 of 2/i)).toBeInTheDocument();
    expect(screen.getByText('anl-page-011')).toBeInTheDocument();
  });

  it('opens the details panel, shows full commit metadata & disclaimers, and navigates to SHAP', async () => {
    vi.spyOn(predictionService, 'fetchHistory').mockImplementation(async (arg) =>
      buildResponse(SAMPLE_RECORDS, typeof arg === 'object' ? arg : {}),
    );

    renderHistoryPage();

    await waitFor(() => {
      expect(screen.getByText('anl-run-001')).toBeInTheDocument();
    });

    const detailsButtons = screen.getAllByRole('button', { name: /^Details$/i });
    fireEvent.click(detailsButtons[0]);

    const panel = await screen.findByLabelText('Analysis record details');
    expect(panel).toHaveTextContent(
      'This record represents the risk assessment generated when this commit was analyzed.',
    );
    expect(panel).toHaveTextContent('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa');
    expect(panel).toHaveTextContent('Not recorded here.');
    expect(panel).toHaveTextContent('POST /api/v1/analyze');

    // Navigate to SHAP page from detail panel link
    fireEvent.click(screen.getByRole('link', { name: /View SHAP Explanation/i }));
    await waitFor(() => {
      expect(screen.getByText('Model Insights SHAP Page Mock')).toBeInTheDocument();
    });
  });

  it('handles refresh feedback, empty states, date validation, and API errors with retry', async () => {
    let callCount = 0;
    vi.spyOn(predictionService, 'fetchHistory').mockImplementation(async () => {
      callCount += 1;
      if (callCount === 1) {
        throw new ApiClientError('History backend unreachable', {
          kind: 'unavailable',
          code: 'service_unavailable',
          status: 503,
        });
      }
      if (callCount === 2) {
        return buildResponse([]);
      }
      return buildResponse(SAMPLE_RECORDS);
    });

    renderHistoryPage();

    // 1) Initial error state with Retry button
    await waitFor(() => {
      expect(
        screen.getAllByText(/History backend unreachable/i).length,
      ).toBeGreaterThanOrEqual(1);
    });
    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));

    // 2) Empty ledger state
    await waitFor(() => {
      expect(
        screen.getByText(/No persisted analyses recorded yet/i),
      ).toBeInTheDocument();
    });

    // 3) Manual Refresh recovers populated records with feedback banner
    fireEvent.click(screen.getByRole('button', { name: /Refresh Ledger/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Ledger refreshed — 4 matching analysis record/i),
      ).toBeInTheDocument();
    });

    // 4) Invalid date range triggers inline alert cleanly
    fireEvent.change(screen.getByLabelText('Filter from date'), {
      target: { value: '2026-12-25' },
    });
    fireEvent.change(screen.getByLabelText('Filter to date'), {
      target: { value: '2026-12-10' },
    });
    await act(async () => {
      await Promise.resolve();
    });
    expect(
      screen.getByRole('alert'),
    ).toHaveTextContent("'From' date must not be later than 'To' date.");
  });
});
