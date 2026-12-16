import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { DemoRepository } from '../../../data/appShellData';
import type { WorkspaceOutletContext } from '../../../layouts/workspaceContext';
import { ApiClientError } from '../../../services/apiClient';
import * as repositoryService from '../../../services/repositoryService';
import type {
  RepositoryDependencyGraphResponse,
  RepositorySummaryItem,
} from '../../../types/api';
import { DependencyGraphPage } from '../DependencyGraphPage';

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
  indexing_status: 'cloning',
  head_sha: null,
  commits_count: 0,
};

const POLYGLOT_GRAPH: RepositoryDependencyGraphResponse = {
  repository_id: 'fastapi',
  head_sha: '1111111111111111111111111111111111111111',
  generated_at_utc: '2026-12-16T15:00:00+00:00',
  graph_status: 'ready',
  message: null,
  files_scanned: 4,
  files_parsed: 4,
  files_failed: 0,
  internal_nodes_count: 3,
  external_nodes_count: 1,
  unresolved_nodes_count: 0,
  total_nodes_count: 4,
  total_edges_count: 4,
  internal_edges_count: 3,
  external_edges_count: 1,
  unresolved_edges_count: 0,
  truncated: false,
  language_counts: { Python: 3, TypeScript: 1 },
  circular_dependencies: [['src/a.py', 'src/b.py']],
  nodes: [
    {
      id: 'file:src/a.py',
      node_kind: 'internal_file',
      file_path: 'src/a.py',
      file_name: 'a.py',
      language: 'Python',
      file_type: 'source',
      dependency_count: 3,
      incoming_count: 1,
      outgoing_count: 2,
    },
    {
      id: 'file:src/b.py',
      node_kind: 'internal_file',
      file_path: 'src/b.py',
      file_name: 'b.py',
      language: 'Python',
      file_type: 'source',
      dependency_count: 2,
      incoming_count: 1,
      outgoing_count: 1,
    },
    {
      id: 'file:web/client.ts',
      node_kind: 'internal_file',
      file_path: 'web/client.ts',
      file_name: 'client.ts',
      language: 'TypeScript',
      file_type: 'source',
      dependency_count: 1,
      incoming_count: 0,
      outgoing_count: 1,
    },
    {
      id: 'ext:python:pydantic',
      node_kind: 'external_package',
      file_path: 'pydantic',
      file_name: 'pydantic',
      language: 'Python',
      file_type: 'external_package',
      dependency_count: 1,
      incoming_count: 1,
      outgoing_count: 0,
    },
  ],
  edges: [
    {
      id: 'edge:a-to-b',
      source: 'file:src/a.py',
      target: 'file:src/b.py',
      dependency_type: 'from_import',
      resolution_status: 'internal',
      raw_specifier: '.b',
    },
    {
      id: 'edge:b-to-a',
      source: 'file:src/b.py',
      target: 'file:src/a.py',
      dependency_type: 'from_import',
      resolution_status: 'internal',
      raw_specifier: '.a',
    },
    {
      id: 'edge:a-to-pydantic',
      source: 'file:src/a.py',
      target: 'ext:python:pydantic',
      dependency_type: 'import',
      resolution_status: 'external',
      raw_specifier: 'pydantic',
    },
    {
      id: 'edge:client-to-a',
      source: 'file:web/client.ts',
      target: 'file:src/a.py',
      dependency_type: 'es_import',
      resolution_status: 'internal',
      raw_specifier: '../src/a',
    },
  ],
};

function renderDependencyPage({
  repos = [FASTAPI_READY, WEB_READY, CLONING_REPO],
  initialSelectedId = 'fastapi',
  route = '/app/dependencies',
  refreshSpy = vi.fn(),
}: {
  repos?: RepositorySummaryItem[];
  initialSelectedId?: string;
  route?: string;
  refreshSpy?: () => void;
} = {}) {
  function Harness() {
    const [selectedId, setSelectedId] = useState(initialSelectedId);
    const current = repos.find((r) => r.repository_id === selectedId) ?? repos[0];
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
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route
            path="/app"
            element={
              <Outlet
                context={
                  {
                    selectedRepo: shellRepo,
                    setSelectedRepo: (r) => setSelectedId(r.id),
                    backendRepositories: repos,
                    reposLoading: false,
                    reposError: null,
                    refreshRepositories: refreshSpy,
                  } satisfies WorkspaceOutletContext
                }
              />
            }
          >
            <Route path="dependencies" element={<DependencyGraphPage />} />
            <Route path="repositories" element={<div>Repositories View</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );
  }

  return render(<Harness />);
}

describe('DependencyGraphPage Live Backend Integration', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows loading state while fetching, renders real nodes/edges, and highlights incoming/outgoing dependencies', async () => {
    let resolveGraph!: (value: RepositoryDependencyGraphResponse) => void;
    const pendingPromise = new Promise<RepositoryDependencyGraphResponse>((resolve) => {
      resolveGraph = resolve;
    });
    const spy = vi
      .spyOn(repositoryService, 'fetchRepositoryDependencies')
      .mockReturnValueOnce(pendingPromise);

    renderDependencyPage();

    expect(
      screen.getByText(/Loading real dependency graph for fastapi\/fastapi/i),
    ).toBeInTheDocument();

    resolveGraph(POLYGLOT_GRAPH);

    await waitFor(() => {
      expect(screen.getByTestId('dep-node-file:src/a.py')).toBeInTheDocument();
    });

    expect(spy).toHaveBeenCalledWith('fastapi', {
      includeExternal: true,
      includeUnresolved: true,
      limitNodes: 250,
      limitEdges: 800,
    });

    // Verify all 4 nodes & 4 directed edges render cleanly without demo banners
    expect(screen.queryByText(/DEMO DATA/i)).not.toBeInTheDocument();
    expect(screen.getByTestId('dep-node-file:src/b.py')).toBeInTheDocument();
    expect(screen.getByTestId('dep-node-file:web/client.ts')).toBeInTheDocument();
    expect(screen.getByTestId('dep-node-ext:python:pydantic')).toBeInTheDocument();
    expect(screen.getByTestId('dep-edge-edge:a-to-b')).toBeInTheDocument();
    expect(screen.getByTestId('dep-edge-edge:b-to-a')).toBeInTheDocument();

    // Select src/a.py and verify incoming callers vs outgoing dependencies
    fireEvent.click(screen.getByTestId('dep-node-file:src/a.py'));
    expect(screen.getByTestId('dep-node-file:src/a.py')).toHaveAttribute(
      'data-relation',
      'selected',
    );
    expect(screen.getByTestId('dep-node-file:web/client.ts')).toHaveAttribute(
      'data-relation',
      'incoming',
    );
    expect(screen.getByTestId('dep-node-ext:python:pydantic')).toHaveAttribute(
      'data-relation',
      'outgoing',
    );
    expect(screen.getByTestId('dep-edge-edge:client-to-a')).toHaveAttribute(
      'data-direction',
      'incoming',
    );
    expect(screen.getByTestId('dep-edge-edge:a-to-pydantic')).toHaveAttribute(
      'data-direction',
      'outgoing',
    );

    // Circular dependency group is displayed cleanly in inspector and footer
    expect(screen.getByText(/1 circular cycle detected/i)).toBeInTheDocument();
    expect(screen.getByText(/Circular Dependency Group/i)).toBeInTheDocument();

    // Selecting ext:python:pydantic updates selection & inspector
    fireEvent.click(screen.getByTestId('dep-node-ext:python:pydantic'));
    expect(screen.getByTestId('dep-node-ext:python:pydantic')).toHaveAttribute(
      'data-relation',
      'selected',
    );
    expect(screen.getByText(/External Package · Type: external_package/i)).toBeInTheDocument();
  });

  it('supports search, language filtering, zoom, fit-to-screen, reset, and repository switching', async () => {
    const fetchSpy = vi
      .spyOn(repositoryService, 'fetchRepositoryDependencies')
      .mockResolvedValueOnce(POLYGLOT_GRAPH)
      .mockResolvedValueOnce({
        ...POLYGLOT_GRAPH,
        repository_id: 'acme-web',
        head_sha: WEB_READY.head_sha,
        files_scanned: 2,
        internal_nodes_count: 1,
        external_nodes_count: 1,
        total_nodes_count: 2,
        total_edges_count: 1,
        internal_edges_count: 0,
        external_edges_count: 1,
        circular_dependencies: [],
        nodes: [
          POLYGLOT_GRAPH.nodes[2],
          {
            id: 'ext:typescript:react',
            node_kind: 'external_package',
            file_path: 'react',
            file_name: 'react',
            language: 'TypeScript',
            file_type: 'external_package',
            dependency_count: 1,
            incoming_count: 1,
            outgoing_count: 0,
          },
        ],
        edges: [
          {
            id: 'edge:client-react',
            source: 'file:web/client.ts',
            target: 'ext:typescript:react',
            dependency_type: 'es_import',
            resolution_status: 'external',
            raw_specifier: 'react',
          },
        ],
      });

    renderDependencyPage();

    await waitFor(() => {
      expect(screen.getByTestId('dep-node-file:web/client.ts')).toBeInTheDocument();
    });

    // Search filters/focuses matching node
    const searchInput = screen.getByLabelText(/Search Files & Packages/i);
    fireEvent.change(searchInput, { target: { value: 'client.ts' } });
    expect(screen.getByTestId('dep-node-file:web/client.ts')).toHaveAttribute(
      'data-selected',
      'true',
    );

    // Filter by Language = TypeScript hides Python nodes
    const langSelect = screen.getByLabelText(/^Language$/i);
    fireEvent.change(langSelect, { target: { value: 'TypeScript' } });
    expect(screen.getByTestId('dep-node-file:web/client.ts')).toBeInTheDocument();
    expect(screen.queryByTestId('dep-node-file:src/a.py')).not.toBeInTheDocument();

    // Zoom in & Fit-to-screen & Reset controls update transform cleanly
    fireEvent.click(screen.getByLabelText('Zoom in graph'));
    expect(screen.getByText('120%')).toBeInTheDocument();
    expect(screen.getByTestId('dependency-graph-world').getAttribute('transform')).toContain(
      'scale(1.2)',
    );

    fireEvent.click(screen.getByLabelText('Fit graph to screen'));
    expect(screen.getByText('100%')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText(/Reset dependency graph view and filters/i));
    expect((langSelect as HTMLSelectElement).value).toBe('All');
    expect((searchInput as HTMLInputElement).value).toBe('');
    expect(screen.getByTestId('dep-node-file:src/a.py')).toBeInTheDocument();

    // Switching repository fetches real dependencies for acme-web
    fireEvent.change(screen.getByLabelText(/^Repository$/i), {
      target: { value: 'acme-web' },
    });
    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith('acme-web', expect.any(Object));
      expect(screen.getByTestId('dep-node-ext:typescript:react')).toBeInTheDocument();
    });
  });

  it('handles empty repository / zero dependencies, unindexed repo, and API failure states cleanly', async () => {
    const fetchSpy = vi
      .spyOn(repositoryService, 'fetchRepositoryDependencies')
      .mockResolvedValueOnce({
        repository_id: 'fastapi',
        head_sha: '1111111111111111111111111111111111111111',
        generated_at_utc: '2026-12-16T15:00:00+00:00',
        graph_status: 'empty',
        message: 'No import dependencies detected across 3 scanned source file(s).',
        files_scanned: 3,
        files_parsed: 3,
        files_failed: 0,
        internal_nodes_count: 0,
        external_nodes_count: 0,
        unresolved_nodes_count: 0,
        total_nodes_count: 0,
        total_edges_count: 0,
        internal_edges_count: 0,
        external_edges_count: 0,
        unresolved_edges_count: 0,
        truncated: false,
        language_counts: { Python: 3 },
        circular_dependencies: [],
        nodes: [],
        edges: [],
      })
      .mockRejectedValueOnce(
        new ApiClientError('Backend service unavailable', {
          kind: 'network',
          code: 'network_error',
        }),
      )
      .mockResolvedValueOnce(POLYGLOT_GRAPH);

    const refreshSpy = vi.fn();
    renderDependencyPage({ refreshSpy });

    // 1. Empty / no dependencies found state
    await waitFor(() => {
      expect(screen.getByText(/No import dependencies found/i)).toBeInTheDocument();
    });
    expect(
      screen.getByText(/No import dependencies detected across 3 scanned source file/i),
    ).toBeInTheDocument();

    // 2. Unindexed repository state (switching to acme-cloning shows status card without calling API)
    fireEvent.change(screen.getByLabelText(/^Repository$/i), {
      target: { value: 'acme-cloning' },
    });
    await waitFor(() => {
      expect(
        screen.getByText(/Dependency graph unavailable until indexing completes/i),
      ).toBeInTheDocument();
    });
    expect(fetchSpy).toHaveBeenCalledTimes(1);

    // 3. API error state with working Retry button
    fireEvent.change(screen.getByLabelText(/^Repository$/i), {
      target: { value: 'acme-web' },
    });
    await waitFor(() => {
      expect(screen.getByText(/Failed to load dependency graph/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    await waitFor(() => {
      expect(refreshSpy).toHaveBeenCalled();
      expect(screen.getByTestId('dep-node-file:src/a.py')).toBeInTheDocument();
    });
  });
});
