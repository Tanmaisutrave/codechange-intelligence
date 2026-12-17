import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { DemoRepository } from '../../../data/appShellData';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as repositoryService from '../../../services/repositoryService';
import type {
  FileRiskCategory,
  FileRiskItem,
  RepositoryFileRiskResponse,
  RepositorySummaryItem,
} from '../../../types/api';
import { FileRiskExplorerPage } from '../FileRiskExplorerPage';

const FASTAPI_READY: RepositorySummaryItem = {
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

const WEB_READY: RepositorySummaryItem = {
  repository_id: 'acme-web',
  full_name: 'acme/web',
  display_name: 'acme/web',
  source_type: 'onboarded_https',
  is_baseline_corpus: false,
  indexing_status: 'ready',
  default_branch: 'main',
  head_sha: '2222222222222222222222222222222222222222',
  commits_count: 42,
  issues_count: null,
  pull_requests_count: null,
  language: 'TypeScript',
  license_spdx: null,
  git_repo_available: true,
  features_indexed: true,
  model_ready: true,
  earliest_commit_utc: '2025-01-01T00:00:00+00:00',
  latest_commit_utc: '2025-04-01T00:00:00+00:00',
  extraction_timestamp_utc: '2025-04-02T00:00:00+00:00',
  last_indexed_utc: '2025-04-02T00:00:00+00:00',
  mvp_scope_note: 'External repo',
};

const CLONING_REPO: RepositorySummaryItem = {
  ...WEB_READY,
  repository_id: 'acme-cloning',
  full_name: 'acme/cloning',
  display_name: 'acme/cloning',
  indexing_status: 'cloning',
  head_sha: null,
  commits_count: 0,
};

const HIGH_RISK_PY: FileRiskItem = {
  file_path: 'fastapi/routing.py',
  file_name: 'routing.py',
  language: 'Python',
  risk_score: 78.4,
  risk_category: 'HIGH',
  risk_classification: 'HIGH',
  indicator_type: 'heuristic_file_risk_indicator',
  formula_version: 'phase1_v1',
  signal_coverage_ratio: 1.0,
  available_signals: [
    'cyclomatic_complexity',
    'total_churn',
    'commit_count',
    'total_dependencies',
    'loc',
  ],
  missing_signals: [],
  supporting_factors: [
    {
      factor_key: 'cyclomatic_complexity',
      label: 'Elevated cyclomatic complexity',
      normalized_score: 0.85,
      weight: 0.3,
      weighted_contribution: 0.255,
      evidence: 'Cyclomatic complexity is 24 with max nesting depth 5.',
    },
    {
      factor_key: 'total_churn',
      label: 'Sustained historical code churn',
      normalized_score: 0.74,
      weight: 0.25,
      weighted_contribution: 0.185,
      evidence: '640 lines changed across 18 commits by 7 authors.',
    },
  ],
  metrics: {
    commit_count: 18,
    recent_commits_30d: 4,
    lines_added_total: 420,
    lines_deleted_total: 220,
    total_churn: 640,
    avg_churn_per_commit: 35.6,
    distinct_authors_count: 7,
    last_modified_utc: '2026-10-20T12:00:00+00:00',
    loc: 480,
    function_count: 19,
    max_nesting_depth: 5,
    cyclomatic_complexity: 24,
    max_function_length: 62,
    file_size_bytes: 18420,
    incoming_dependencies: 9,
    outgoing_dependencies: 5,
    total_dependencies: 14,
    in_circular_dependency: true,
    structural_parse_status: 'parsed',
  },
  validation_warnings: [],
  limitation_note: null,
};

const MEDIUM_RISK_TS: FileRiskItem = {
  file_path: 'frontend/router.ts',
  file_name: 'router.ts',
  language: 'TypeScript',
  risk_score: 36.5,
  risk_category: 'MEDIUM',
  risk_classification: 'MEDIUM',
  indicator_type: 'heuristic_file_risk_indicator',
  formula_version: 'phase1_v1',
  signal_coverage_ratio: 0.8,
  available_signals: ['cyclomatic_complexity', 'total_churn', 'commit_count'],
  missing_signals: ['max_function_length'],
  supporting_factors: [
    {
      factor_key: 'commit_count',
      label: 'Moderate historical revision frequency',
      normalized_score: 0.5,
      weight: 0.2,
      weighted_contribution: 0.1,
      evidence: 'Modified in 8 commits with 112 lines of churn.',
    },
  ],
  metrics: {
    commit_count: 8,
    recent_commits_30d: 1,
    lines_added_total: 80,
    lines_deleted_total: 32,
    total_churn: 112,
    avg_churn_per_commit: 14.0,
    distinct_authors_count: 3,
    last_modified_utc: '2026-10-15T10:00:00+00:00',
    loc: 145,
    function_count: 6,
    max_nesting_depth: 2,
    cyclomatic_complexity: 6,
    max_function_length: null,
    file_size_bytes: 4920,
    incoming_dependencies: 3,
    outgoing_dependencies: 4,
    total_dependencies: 7,
    in_circular_dependency: false,
    structural_parse_status: 'parsed',
  },
  validation_warnings: [],
  limitation_note: null,
};

const LOW_RISK_PY: FileRiskItem = {
  file_path: 'fastapi/constants.py',
  file_name: 'constants.py',
  language: 'Python',
  risk_score: 12.5,
  risk_category: 'LOW',
  risk_classification: 'LOW',
  indicator_type: 'heuristic_file_risk_indicator',
  formula_version: 'phase1_v1',
  signal_coverage_ratio: 1.0,
  available_signals: ['loc', 'commit_count'],
  missing_signals: [],
  supporting_factors: [
    {
      factor_key: 'loc',
      label: 'Small file footprint',
      normalized_score: 0.1,
      weight: 0.15,
      weighted_contribution: 0.015,
      evidence: '24 lines of code with low branching complexity.',
    },
  ],
  metrics: {
    commit_count: 2,
    recent_commits_30d: 0,
    lines_added_total: 24,
    lines_deleted_total: 2,
    total_churn: 26,
    avg_churn_per_commit: 13.0,
    distinct_authors_count: 1,
    last_modified_utc: '2026-06-01T08:00:00+00:00',
    loc: 24,
    function_count: 0,
    max_nesting_depth: 0,
    cyclomatic_complexity: 1,
    max_function_length: 0,
    file_size_bytes: 640,
    incoming_dependencies: 2,
    outgoing_dependencies: 0,
    total_dependencies: 2,
    in_circular_dependency: false,
    structural_parse_status: 'parsed',
  },
  validation_warnings: [],
  limitation_note: null,
};

const UNAVAILABLE_BIN: FileRiskItem = {
  file_path: 'assets/logo.png',
  file_name: 'logo.png',
  language: 'Unknown',
  risk_score: null,
  risk_category: 'UNAVAILABLE',
  risk_classification: 'UNAVAILABLE',
  indicator_type: 'heuristic_file_risk_indicator',
  formula_version: 'phase1_v1',
  signal_coverage_ratio: 0,
  available_signals: [],
  missing_signals: ['cyclomatic_complexity', 'total_churn', 'loc'],
  supporting_factors: [],
  metrics: {
    commit_count: 1,
    recent_commits_30d: 0,
    lines_added_total: null,
    lines_deleted_total: null,
    total_churn: null,
    avg_churn_per_commit: null,
    distinct_authors_count: 1,
    last_modified_utc: '2026-01-10T00:00:00+00:00',
    loc: null,
    function_count: null,
    max_nesting_depth: null,
    cyclomatic_complexity: null,
    max_function_length: null,
    file_size_bytes: 12400,
    incoming_dependencies: 0,
    outgoing_dependencies: 0,
    total_dependencies: 0,
    in_circular_dependency: false,
    structural_parse_status: 'binary_or_unsupported',
  },
  validation_warnings: ['Binary or unsupported asset skipped during structural parsing.'],
  limitation_note: 'Insufficient static or churn evidence for heuristic scoring.',
};

const ALL_FASTAPI_FILES: FileRiskItem[] = [
  HIGH_RISK_PY,
  MEDIUM_RISK_TS,
  LOW_RISK_PY,
  UNAVAILABLE_BIN,
];

function buildMockFileRiskResponse(
  allFiles: FileRiskItem[],
  options?: {
    repositoryId?: string;
    riskCategory?: FileRiskCategory;
    search?: string;
    language?: string;
    sortBy?: string;
    sortOrder?: 'asc' | 'desc';
    analysisStatus?: RepositoryFileRiskResponse['analysis_status'];
    message?: string | null;
  },
): RepositoryFileRiskResponse {
  const highCount = allFiles.filter((f) => f.risk_category === 'HIGH').length;
  const medCount = allFiles.filter((f) => f.risk_category === 'MEDIUM').length;
  const lowCount = allFiles.filter((f) => f.risk_category === 'LOW').length;
  const unavailCount = allFiles.filter((f) => f.risk_category === 'UNAVAILABLE').length;

  const languageCounts: Record<string, number> = {};
  for (const file of allFiles) {
    languageCounts[file.language] = (languageCounts[file.language] ?? 0) + 1;
  }

  let filtered = [...allFiles];
  if (options?.riskCategory) {
    filtered = filtered.filter((f) => f.risk_category === options.riskCategory);
  }
  if (options?.language) {
    filtered = filtered.filter((f) => f.language === options.language);
  }
  if (options?.search) {
    const q = options.search.toLowerCase();
    filtered = filtered.filter(
      (f) => f.file_path.toLowerCase().includes(q) || f.file_name.toLowerCase().includes(q),
    );
  }
  if (options?.sortBy === 'churn') {
    filtered.sort((a, b) =>
      options?.sortOrder === 'asc'
        ? (a.metrics.total_churn ?? -1) - (b.metrics.total_churn ?? -1)
        : (b.metrics.total_churn ?? -1) - (a.metrics.total_churn ?? -1),
    );
  } else if (options?.sortBy === 'file_path') {
    filtered.sort((a, b) =>
      options?.sortOrder === 'asc'
        ? a.file_path.localeCompare(b.file_path)
        : b.file_path.localeCompare(a.file_path),
    );
  } else {
    filtered.sort((a, b) =>
      options?.sortOrder === 'asc'
        ? (a.risk_score ?? 999) - (b.risk_score ?? 999)
        : (b.risk_score ?? -1) - (a.risk_score ?? -1),
    );
  }

  return {
    repository_id: options?.repositoryId ?? 'fastapi',
    head_sha: '1111111111111111111111111111111111111111',
    analysis_timestamp_utc: '2026-12-17T10:30:00+00:00',
    analysis_status: options?.analysisStatus ?? 'ready',
    message: options?.message ?? null,
    indicator_type: 'heuristic_file_risk_indicator',
    formula_version: 'phase1_v1',
    model_scope_note:
      'File-level indicators are deterministic structural/churn heuristics, separate from the commit-level baseline_v1_68 ML model.',
    classification_boundaries: {
      HIGH: 'risk_score >= 0.65',
      MEDIUM: '0.35 <= risk_score < 0.65',
      LOW: 'risk_score < 0.35',
      UNAVAILABLE: 'Insufficient signal coverage',
    },
    total_files: allFiles.length,
    high_risk_count: highCount,
    medium_risk_count: medCount,
    low_risk_count: lowCount,
    unavailable_count: unavailCount,
    language_counts: languageCounts,
    filtered_count: filtered.length,
    returned_count: filtered.length,
    limit: 50,
    offset: 0,
    has_more: false,
    truncated: false,
    files: filtered,
  };
}

function renderFileRiskExplorer(
  initialRepoId = 'fastapi',
  repositories: RepositorySummaryItem[] = [FASTAPI_READY, WEB_READY],
) {
  function Harness() {
    const initialSummary =
      repositories.find((r) => r.repository_id === initialRepoId) ?? repositories[0];
    const parts = initialSummary.full_name.split('/');
    const [selectedRepo, setSelectedRepo] = useState<DemoRepository>({
      id: initialSummary.repository_id,
      name: parts.length > 1 ? parts[1] : initialSummary.full_name,
      owner: parts.length > 1 ? parts[0] : initialSummary.repository_id,
      branch: initialSummary.default_branch ?? 'main',
      lastCommit: initialSummary.head_sha?.slice(0, 10) ?? '—',
      lastCommitSummary: initialSummary.mvp_scope_note,
      filesTracked: 0,
      commitsIndexed: initialSummary.commits_count,
      illustrativeRisk: 'Low',
      illustrativeScore: 0,
      primaryLanguage: initialSummary.language ?? 'Unknown',
      recentActivity: [],
    });

    const ctx: WorkspaceOutletContext = {
      selectedRepo,
      setSelectedRepo,
      backendRepositories: repositories,
      reposLoading: false,
      reposError: null,
      refreshRepositories: vi.fn(),
    };

    return <Outlet context={ctx} />;
  }

  return render(
    <MemoryRouter initialEntries={['/app/files']}>
      <Routes>
        <Route element={<Harness />}>
          <Route path="/app/files" element={<FileRiskExplorerPage />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('FileRiskExplorerPage (Phase 3 Interactive Explorer)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows loading skeleton state before file risk response resolves', () => {
    vi.spyOn(repositoryService, 'fetchRepositoryFileRisks').mockImplementation(
      () => new Promise(() => undefined),
    );

    renderFileRiskExplorer();

    expect(
      screen.getByText(/Loading file risk classifications for fastapi\/fastapi/i),
    ).toBeInTheDocument();
  });

  it('renders backend summary counts, defaults to High Risk when available, and populates detail dossier', async () => {
    const spy = vi
      .spyOn(repositoryService, 'fetchRepositoryFileRisks')
      .mockImplementation(async (_repoId, options) =>
        buildMockFileRiskResponse(ALL_FASTAPI_FILES, {
          riskCategory: options?.riskCategory,
          search: options?.search,
          language: options?.language,
          sortBy: options?.sortBy,
          sortOrder: options?.sortOrder,
        }),
      );

    renderFileRiskExplorer();

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/routing.py')).toBeInTheDocument();
    });

    // Smart default activates High Risk filter when high_risk_count > 0.
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith(
      'fastapi',
      expect.objectContaining({ sortBy: 'risk_score', sortOrder: 'desc' }),
    );
    expect(screen.getByRole('button', { name: /^High Risk\b/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.queryByTestId('file-risk-row-frontend/router.ts')).not.toBeInTheDocument();

    // Summary strip displays exact backend counts.
    const highCard = screen.getByRole('button', { name: /High Risk Files/i });
    expect(highCard).toHaveTextContent('1');
    const totalCard = screen.getByRole('button', { name: /Total Files/i });
    expect(totalCard).toHaveTextContent('4');
    const unavailableCard = screen.getByRole('button', { name: /Unavailable Files/i });
    expect(unavailableCard).toHaveTextContent('1');

    // Detail panel displays selected high-risk file and evidence-based testing notes.
    const details = screen.getByLabelText('File risk details');
    expect(details).toHaveTextContent('fastapi/routing.py');
    expect(details).toHaveTextContent('78.4/100');
    expect(details).toHaveTextContent('Elevated cyclomatic complexity');
    expect(details).toHaveTextContent('Evidence-Based Testing Focus');
  });

  it('switches risk categories, searches by path, filters by language, sorts, and clears filters together', async () => {
    vi.spyOn(repositoryService, 'fetchRepositoryFileRisks').mockImplementation(
      async (_repoId, options) =>
        buildMockFileRiskResponse(ALL_FASTAPI_FILES, {
          riskCategory: options?.riskCategory,
          search: options?.search,
          language: options?.language,
          sortBy: options?.sortBy,
          sortOrder: options?.sortOrder,
        }),
    );

    renderFileRiskExplorer();

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/routing.py')).toBeInTheDocument();
    });

    // Switch to All Files via category filter tab.
    fireEvent.click(screen.getByRole('button', { name: /^All Files/i }));

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-frontend/router.ts')).toBeInTheDocument();
      expect(screen.getByTestId('file-risk-row-fastapi/constants.py')).toBeInTheDocument();
      expect(screen.getByTestId('file-risk-row-assets/logo.png')).toBeInTheDocument();
    });

    // Click low-risk file and confirm no fabricated testing focus triggers are rendered.
    fireEvent.click(screen.getByTestId('file-risk-row-fastapi/constants.py'));
    const details = screen.getByLabelText('File risk details');
    expect(details).toHaveTextContent('fastapi/constants.py');
    expect(details).not.toHaveTextContent('Evidence-Based Testing Focus');

    // Click unavailable file to inspect limitation note.
    fireEvent.click(screen.getByTestId('file-risk-row-assets/logo.png'));
    expect(details).toHaveTextContent('Insufficient static or churn evidence');

    // Sort by filename ascending cleanly reorders rows via backend sortBy: 'file_path'.
    const sortSelect = screen.getByLabelText('Sort files') as HTMLSelectElement;
    fireEvent.change(sortSelect, { target: { value: 'filename_asc' } });
    await waitFor(() => {
      const rowsAfterSort = screen
        .getAllByTestId(/^file-risk-row-/)
        .map((el) => el.getAttribute('data-testid'));
      expect(rowsAfterSort).toEqual([
        'file-risk-row-assets/logo.png',
        'file-risk-row-fastapi/constants.py',
        'file-risk-row-fastapi/routing.py',
        'file-risk-row-frontend/router.ts',
      ]);
    });

    // Filter by Python + Search 'routing' -> combined filtering narrows down to routing.py.
    const languageSelect = screen.getByLabelText('Filter by programming language');
    fireEvent.change(languageSelect, { target: { value: 'Python' } });
    const searchInput = screen.getByLabelText('Search filename or file path');
    fireEvent.change(searchInput, { target: { value: 'routing' } });

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/routing.py')).toBeInTheDocument();
      expect(screen.queryByTestId('file-risk-row-fastapi/constants.py')).not.toBeInTheDocument();
      expect(screen.queryByTestId('file-risk-row-frontend/router.ts')).not.toBeInTheDocument();
    });

    // Clear Filters resets search and language while keeping All Files or current view intact.
    fireEvent.click(screen.getByRole('button', { name: /Clear Filters/i }));
    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/constants.py')).toBeInTheDocument();
      expect(screen.getByTestId('file-risk-row-frontend/router.ts')).toBeInTheDocument();
    });

    // Searching with no matches renders clear empty-search prompt instead of crashing.
    fireEvent.change(searchInput, { target: { value: 'nonexistent_module_xyz' } });
    await waitFor(() => {
      expect(
        screen.getByText(/No files match "nonexistent_module_xyz" with the current filters/i),
      ).toBeInTheDocument();
    });
  });

  it('defaults to Medium Risk when zero high-risk files exist and exposes zero high-risk empty state if HIGH clicked', async () => {
    const noHighFiles = [MEDIUM_RISK_TS, LOW_RISK_PY];
    const spy = vi
      .spyOn(repositoryService, 'fetchRepositoryFileRisks')
      .mockImplementation(async (_repoId, options) =>
        buildMockFileRiskResponse(noHighFiles, {
          repositoryId: 'acme-web',
          riskCategory: options?.riskCategory,
        }),
      );

    renderFileRiskExplorer('acme-web');

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-frontend/router.ts')).toBeInTheDocument();
    });

    expect(spy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: /^Medium Risk\b/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByText(/0 high-risk files detected in acme\/web/i)).toBeInTheDocument();
    expect(screen.queryByTestId('file-risk-row-fastapi/constants.py')).not.toBeInTheDocument();

    // Selecting High Risk card sends server filter and reveals empty high-risk table message.
    fireEvent.click(screen.getByRole('button', { name: /High Risk Files/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith(
        'acme-web',
        expect.objectContaining({ riskCategory: 'HIGH' }),
      );
      expect(
        screen.getByText(/No high-risk files were detected in this repository/i),
      ).toBeInTheDocument();
    });
  });

  it('handles empty repository, not-indexed repository, unavailable analysis, and API failure with retry', async () => {
    // 1. Not-indexed repository (cloning) does not call file-risks API prematurely.
    const spy = vi.spyOn(repositoryService, 'fetchRepositoryFileRisks');
    const { unmount } = renderFileRiskExplorer('acme-cloning', [CLONING_REPO]);
    await waitFor(() => {
      expect(
        screen.getByText(/File risk analysis unavailable until indexing completes/i),
      ).toBeInTheDocument();
    });
    expect(spy).not.toHaveBeenCalled();
    unmount();

    // 2. Empty repository status.
    spy.mockResolvedValueOnce(
      buildMockFileRiskResponse([], {
        analysisStatus: 'empty',
        message: 'Repository HEAD has no source files.',
      }),
    );
    const emptyRender = renderFileRiskExplorer();
    await waitFor(() => {
      expect(screen.getByText(/No files indexed for risk classification/i)).toBeInTheDocument();
    });
    emptyRender.unmount();

    // 3. Unavailable analysis status.
    spy.mockResolvedValueOnce(
      buildMockFileRiskResponse([], {
        analysisStatus: 'unavailable',
        message: 'File risk manifest not yet generated.',
      }),
    );
    const unavailableRender = renderFileRiskExplorer();
    await waitFor(() => {
      expect(
        screen.getByText(/File risk analysis is unavailable for this repository/i),
      ).toBeInTheDocument();
    });
    unavailableRender.unmount();

    // 4. API failure followed by successful retry.
    spy
      .mockRejectedValueOnce(
        new ApiClientError('Backend temporarily unavailable', {
          kind: 'unavailable',
          code: 'SERVICE_UNAVAILABLE',
          status: 503,
        }),
      )
      .mockImplementation(async () => buildMockFileRiskResponse(ALL_FASTAPI_FILES));

    renderFileRiskExplorer();
    await waitFor(() => {
      expect(screen.getByText(/Failed to load file risk classifications/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/routing.py')).toBeInTheDocument();
    });
  });

  it('enables initial bootstrap pagination on large repositories, surfaces failed analysis, and resets on repo switch', async () => {
    const manyHighFiles: FileRiskItem[] = Array.from({ length: 120 }, (_, idx) => ({
      ...HIGH_RISK_PY,
      file_path: `fastapi/mod_${idx.toString().padStart(3, '0')}.py`,
      file_name: `mod_${idx.toString().padStart(3, '0')}.py`,
      risk_score: Number((95 - idx * 0.2).toFixed(2)),
    }));

    const spy = vi
      .spyOn(repositoryService, 'fetchRepositoryFileRisks')
      .mockImplementation(async (repoId, options) => {
        if (repoId === 'acme-web') {
          return buildMockFileRiskResponse([MEDIUM_RISK_TS], {
            repositoryId: 'acme-web',
            analysisStatus: 'failed',
            message: 'AST scanner failed cleanly.',
          });
        }
        const offset = options?.offset ?? 0;
        const limit = options?.limit ?? 100;
        const pageSlice = manyHighFiles.slice(offset, offset + limit);
        return {
          ...buildMockFileRiskResponse(manyHighFiles, {
            repositoryId: 'fastapi',
            riskCategory: options?.riskCategory,
          }),
          filtered_count: manyHighFiles.length,
          returned_count: pageSlice.length,
          offset,
          limit,
          has_more: offset + pageSlice.length < manyHighFiles.length,
          truncated: manyHighFiles.length > pageSlice.length,
          files: pageSlice,
        };
      });

    renderFileRiskExplorer();

    await waitFor(() => {
      expect(screen.getByTestId('file-risk-row-fastapi/mod_000.py')).toBeInTheDocument();
    });

    // Regression fix: Next pagination button must be enabled immediately on >100 HIGH files
    const nextBtn = screen.getByRole('button', { name: /Next/i });
    expect(nextBtn).toBeEnabled();
    expect(screen.getByText(/Showing 1–100 of 120 matching files/i)).toBeInTheDocument();

    fireEvent.click(nextBtn);
    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith(
        'fastapi',
        expect.objectContaining({
          riskCategory: 'HIGH',
          offset: 100,
          limit: 100,
        }),
      );
      expect(screen.getByTestId('file-risk-row-fastapi/mod_100.py')).toBeInTheDocument();
    });

    // Switching repository to one with analysis_status='failed' blocks stale files and renders error notice
    const repoSelect = screen.getByLabelText('Active Repository');
    fireEvent.change(repoSelect, { target: { value: 'acme-web' } });
    await waitFor(() => {
      expect(screen.getByText(/File risk analysis failed/i)).toBeInTheDocument();
      expect(screen.getByText(/AST scanner failed cleanly/i)).toBeInTheDocument();
      expect(screen.queryByTestId('file-risk-row-fastapi/mod_100.py')).not.toBeInTheDocument();
    });
  });
});
