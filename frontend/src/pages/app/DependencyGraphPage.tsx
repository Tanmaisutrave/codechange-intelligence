import { AlertTriangle, GitBranch, Network, RefreshCw } from 'lucide-react';
import { Component, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ErrorInfo, ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { DependencyControls } from '../../components/dependencies/DependencyControls';
import { DependencyGraphCanvas } from '../../components/dependencies/DependencyGraphCanvas';
import { DependencyInspector } from '../../components/dependencies/DependencyInspector';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { ApiClientError, formatApiError } from '../../services/apiClient';
import { fetchRepositoryDependencies } from '../../services/repositoryService';
import type {
  DependencyGraphNode,
  RepositoryDependencyGraphResponse,
} from '../../types/api';
import {
  computeCircularNodeIds,
  computeHubThreshold,
  computeLayeredGraphLayout,
  computeReachableGraph,
  selectBoundedVisibleSubgraph,
} from '../../utils/dependencyGraphLayout';

interface GraphBoundaryProps {
  onResetView: () => void;
  children: ReactNode;
}

interface GraphBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

class GraphRenderErrorBoundary extends Component<
  GraphBoundaryProps,
  GraphBoundaryState
> {
  state: GraphBoundaryState = { hasError: false, errorMessage: '' };

  static getDerivedStateFromError(error: Error): GraphBoundaryState {
    return {
      hasError: true,
      errorMessage: error.message || 'Unexpected graph rendering error.',
    };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Handled via fallback UI cleanly without leaking stack traces to DOM
  }

  render() {
    if (this.state.hasError) {
      return (
        <ErrorState
          title="Graph rendering failed"
          description={this.state.errorMessage}
          onRetry={() => {
            this.setState({ hasError: false, errorMessage: '' });
            this.props.onResetView();
          }}
        />
      );
    }
    return this.props.children;
  }
}

export function DependencyGraphPage() {
  const {
    selectedRepo,
    setSelectedRepo,
    backendRepositories,
    reposLoading,
    reposError,
    refreshRepositories,
  } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const fileParam = searchParams.get('file');

  const activeRepo = useMemo(
    () =>
      backendRepositories.find((r) => r.repository_id === selectedRepo.id) ?? null,
    [backendRepositories, selectedRepo.id],
  );
  const activeRepoName = activeRepo?.full_name ?? selectedRepo.name;
  const activeRepoStatus = activeRepo?.indexing_status ?? 'ready';
  const activeReady = activeRepoStatus === 'ready';

  const [includeExternal, setIncludeExternal] = useState(true);
  const [includeUnresolved, setIncludeUnresolved] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [languageFilter, setLanguageFilter] = useState('All');
  const [hubsOnly, setHubsOnly] = useState(false);
  const [depth, setDepth] = useState<1 | 2>(1);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [visibleNodeCap, setVisibleNodeCap] = useState(60);
  const [manualSelection, setManualSelection] = useState<{
    repoId: string;
    param: string | null;
    nodeId: string;
  } | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  const [graphData, setGraphData] =
    useState<RepositoryDependencyGraphResponse | null>(null);
  const [graphLoading, setGraphLoading] = useState(true);
  const [graphError, setGraphError] = useState<unknown>(null);

  const requestIdRef = useRef(0);

  const loadGraph = useCallback(async () => {
    const reqId = ++requestIdRef.current;

    if (!activeReady) {
      setGraphData(null);
      setGraphError(null);
      setGraphLoading(false);
      return;
    }

    setGraphLoading(true);
    setGraphError(null);
    try {
      const res = await fetchRepositoryDependencies(selectedRepo.id, {
        includeExternal,
        includeUnresolved,
        limitNodes: 250,
        limitEdges: 800,
      });
      if (requestIdRef.current !== reqId) return;
      setGraphData(res);
    } catch (err) {
      if (requestIdRef.current !== reqId) return;
      setGraphError(err);
      setGraphData(null);
    } finally {
      if (requestIdRef.current === reqId) {
        setGraphLoading(false);
      }
    }
  }, [
    activeReady,
    includeExternal,
    includeUnresolved,
    selectedRepo.id,
  ]);

  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadGraph();
  }, [
    activeRepo?.head_sha,
    activeRepo?.last_indexed_utc,
    loadGraph,
    reloadNonce,
  ]);

  const clearFileParam = () => {
    if (fileParam) {
      setSearchParams({}, { replace: true });
    }
  };

  const handleSelectRepo = (nextRepoId: string) => {
    const found = backendRepositories.find((r) => r.repository_id === nextRepoId);
    if (!found) return;
    clearFileParam();
    setManualSelection(null);
    setLanguageFilter('All');
    setSearchQuery('');
    setHubsOnly(false);
    setVisibleNodeCap(60);
    setPan({ x: 0, y: 0 });
    setZoom(1);

    const parts = found.full_name.split('/');
    setSelectedRepo({
      id: found.repository_id,
      owner: parts.length > 1 ? parts[0] : found.repository_id,
      name: parts.length > 1 ? parts[1] : found.full_name,
      branch: found.default_branch ?? 'main',
      lastCommit: found.head_sha ? found.head_sha.slice(0, 10) : '—',
      lastCommitSummary: found.mvp_scope_note,
      filesTracked: 0,
      commitsIndexed: found.commits_count,
      illustrativeRisk: 'Low',
      illustrativeScore: 0,
      primaryLanguage: found.language ?? 'Unknown',
      recentActivity: [],
    });
  };

  const handleFitToScreen = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  const handleReset = () => {
    clearFileParam();
    setSearchQuery('');
    setLanguageFilter('All');
    setIncludeExternal(true);
    setIncludeUnresolved(true);
    setHubsOnly(false);
    setDepth(1);
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setVisibleNodeCap(60);
    setManualSelection(null);
  };

  const handleRefresh = () => {
    refreshRepositories();
    setReloadNonce((n) => n + 1);
  };

  const allNodes = useMemo(() => graphData?.nodes ?? [], [graphData]);
  const allEdges = useMemo(() => graphData?.edges ?? [], [graphData]);
  const circularDependencies = useMemo(
    () => graphData?.circular_dependencies ?? [],
    [graphData],
  );

  const hubThreshold = useMemo(() => computeHubThreshold(allNodes), [allNodes]);
  const circularNodeIds = useMemo(
    () => computeCircularNodeIds(circularDependencies),
    [circularDependencies],
  );

  const availableLanguages = useMemo(() => {
    const langs = new Set<string>();
    for (const node of allNodes) {
      if (node.language) langs.add(node.language);
    }
    return Array.from(langs).sort((a, b) => a.localeCompare(b));
  }, [allNodes]);

  const filteredNodes = useMemo(() => {
    return allNodes.filter((node) => {
      if (languageFilter !== 'All' && node.language !== languageFilter) {
        return false;
      }
      if (
        hubsOnly &&
        !(
          node.node_kind === 'internal_file' &&
          node.dependency_count >= hubThreshold
        )
      ) {
        return false;
      }
      return true;
    });
  }, [allNodes, hubThreshold, hubsOnly, languageFilter]);

  const filteredEdges = useMemo(() => {
    const visibleIds = new Set(filteredNodes.map((n) => n.id));
    return allEdges.filter(
      (e) => visibleIds.has(e.source) && visibleIds.has(e.target),
    );
  }, [allEdges, filteredNodes]);

  const matchedSearchIds = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return new Set<string>();
    return new Set(
      filteredNodes
        .filter(
          (n) =>
            n.file_name.toLowerCase().includes(q) ||
            n.file_path.toLowerCase().includes(q) ||
            n.language.toLowerCase().includes(q),
        )
        .map((n) => n.id),
    );
  }, [filteredNodes, searchQuery]);

  const paramMatchedNode = useMemo(() => {
    if (!fileParam) return null;
    return (
      filteredNodes.find(
        (n) => n.file_path === fileParam || n.file_name === fileParam,
      ) ?? null
    );
  }, [fileParam, filteredNodes]);

  const selectedNode: DependencyGraphNode | null = useMemo(() => {
    const preferredId =
      manualSelection &&
      manualSelection.repoId === selectedRepo.id &&
      manualSelection.param === fileParam
        ? manualSelection.nodeId
        : paramMatchedNode?.id ?? null;

    if (preferredId) {
      const found = filteredNodes.find((n) => n.id === preferredId);
      if (found) return found;
    }
    if (matchedSearchIds.size > 0) {
      const firstHit = filteredNodes.find((n) => matchedSearchIds.has(n.id));
      if (firstHit) return firstHit;
    }
    return filteredNodes[0] ?? null;
  }, [
    fileParam,
    filteredNodes,
    manualSelection,
    matchedSearchIds,
    paramMatchedNode,
    selectedRepo.id,
  ]);

  const { visibleNodes, visibleEdges, isViewCapped } = useMemo(
    () =>
      selectBoundedVisibleSubgraph(
        filteredNodes,
        filteredEdges,
        selectedNode?.id ?? '',
        matchedSearchIds,
        visibleNodeCap,
      ),
    [filteredEdges, filteredNodes, matchedSearchIds, selectedNode?.id, visibleNodeCap],
  );

  const reachability = useMemo(() => {
    if (!selectedNode) {
      return computeReachableGraph('', visibleEdges, depth);
    }
    return computeReachableGraph(selectedNode.id, visibleEdges, depth);
  }, [depth, selectedNode, visibleEdges]);

  const incomingNodes = useMemo(
    () => filteredNodes.filter((n) => reachability.incomingIds.has(n.id)),
    [filteredNodes, reachability.incomingIds],
  );
  const outgoingNodes = useMemo(
    () => filteredNodes.filter((n) => reachability.outgoingIds.has(n.id)),
    [filteredNodes, reachability.outgoingIds],
  );

  const graphLayout = useMemo(
    () =>
      computeLayeredGraphLayout(
        visibleNodes,
        visibleEdges,
        circularNodeIds,
        hubThreshold,
      ),
    [circularNodeIds, hubThreshold, visibleEdges, visibleNodes],
  );

  const isNotReadyApiError =
    graphError instanceof ApiClientError && graphError.status === 409;

  return (
    <div className="space-y-8">
      <PageHeader
        index="04"
        label="Blast Radius Topology"
        title="Dependency Intelligence"
        description="Inspect real AST and Tree-sitter extracted file dependencies, external package imports, and circular chains across indexed repositories."
        badge={
          <span className="border border-[#72947B]/50 bg-[#72947B]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#4B6B54] uppercase">
            {graphData?.graph_status === 'ready'
              ? `LIVE GRAPH · ${graphData.total_edges_count} Edges`
              : activeReady
                ? 'LIVE AST GRAPH'
                : `INDEXING · ${activeRepoStatus}`}
          </span>
        }
      />

      <DependencyControls
        repositories={backendRepositories}
        selectedRepoId={selectedRepo.id}
        onSelectRepo={handleSelectRepo}
        searchQuery={searchQuery}
        onChangeSearch={setSearchQuery}
        languageFilter={languageFilter}
        availableLanguages={availableLanguages}
        onChangeLanguageFilter={setLanguageFilter}
        includeExternal={includeExternal}
        onToggleIncludeExternal={setIncludeExternal}
        includeUnresolved={includeUnresolved}
        onToggleIncludeUnresolved={setIncludeUnresolved}
        hubsOnly={hubsOnly}
        onToggleHubsOnly={setHubsOnly}
        depth={depth}
        onChangeDepth={setDepth}
        zoom={zoom}
        onZoomIn={() =>
          setZoom((z) => Math.min(2.5, Number((z + 0.2).toFixed(2))))
        }
        onZoomOut={() =>
          setZoom((z) => Math.max(0.5, Number((z - 0.2).toFixed(2))))
        }
        onFitToScreen={handleFitToScreen}
        onReset={handleReset}
        onRefresh={handleRefresh}
        loading={graphLoading || reposLoading}
      />

      {/* State 1: Initial loading / fetching graph */}
      {(reposLoading && backendRepositories.length === 0) || graphLoading ? (
        <LoadingState
          label={`Loading real dependency graph for ${activeRepoName}...`}
        />
      ) : reposError && backendRepositories.length === 0 ? (
        /* State 2: Backend repository listing unavailable */
        <ErrorState
          title="Unable to reach repository index"
          description={formatApiError(reposError).message}
          onRetry={handleRefresh}
        />
      ) : !activeReady || isNotReadyApiError ? (
        /* State 3: Unindexed / in-progress / failed repository */
        <section
          role="status"
          className="border border-[#D99442]/50 bg-[#F3F1E8] p-6 sm:p-8"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center border border-[#D99442]/45 bg-[#D99442]/12 text-[#9A631A]">
                <AlertTriangle className="h-5 w-5" />
              </span>
              <div>
                <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#9A631A] uppercase">
                  Repository Not Ready · {activeRepoStatus}
                </span>
                <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                  Dependency graph unavailable until indexing completes
                </h2>
                <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-[#77766F]">
                  {isNotReadyApiError
                    ? formatApiError(graphError).message
                    : activeRepo?.indexing_error ||
                      `Repository "${activeRepoName}" is currently in "${activeRepoStatus}" state. Dependency extraction runs automatically after commit extraction completes.`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/55 px-3.5 py-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Refresh Status</span>
              </button>
              <Link
                to="/app/repositories"
                className="inline-flex items-center gap-1.5 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] hover:bg-[#A94C31]"
              >
                <GitBranch className="h-3.5 w-3.5" />
                <span>Open Repositories</span>
              </Link>
            </div>
          </div>
        </section>
      ) : graphError ? (
        /* State 4: API error */
        <ErrorState
          title="Failed to load dependency graph"
          description={formatApiError(graphError).message}
          onRetry={handleRefresh}
        />
      ) : !graphData ||
        graphData.graph_status === 'failed' ? (
        /* State 5: Backend extraction failure */
        <ErrorState
          title="Dependency extraction failed"
          description={
            graphData?.message ??
            'Dependency extraction could not complete for the current repository snapshot.'
          }
          onRetry={handleRefresh}
        />
      ) : graphData.graph_status === 'unavailable' ? (
        /* State 6: Working tree unavailable locally */
        <EmptyState
          icon={Network}
          eyebrow="Working Tree Unavailable"
          repositoryLabel={activeRepoName}
          statusLabel="Unavailable"
          title="Source checkout missing for dependency analysis"
          description={
            graphData.message ??
            'No local repository checkout was found on the backend to extract file imports.'
          }
          plannedCapabilities={[
            'Re-index the repository from Repositories to clone and extract fresh file dependencies',
            'Production ML commit predictions remain available for indexed commit history',
          ]}
        />
      ) : graphData.graph_status === 'empty' ? (
        /* State 7: Empty repository vs No dependencies found */
        <div className="space-y-4">
          <EmptyState
            icon={Network}
            eyebrow={
              graphData.files_scanned === 0
                ? 'Empty Source Tree'
                : 'No Dependencies Detected'
            }
            repositoryLabel={activeRepoName}
            statusLabel={
              graphData.files_scanned === 0 ? 'Empty Repository' : '0 Edges'
            }
            title={
              graphData.files_scanned === 0
                ? 'No supported source files found in this repository'
                : 'No import dependencies found'
            }
            description={
              graphData.message ??
              `Scanned ${graphData.files_scanned} source file(s) without finding import or re-export relationships.`
            }
            plannedCapabilities={[
              'Supported dependency languages: Python, JavaScript, TypeScript, Java, and Go',
              includeExternal === false || includeUnresolved === false
                ? 'External or unresolved visibility filters are currently disabled — click Reset to view all dependency edges'
                : 'Add or re-index source modules with import/require statements to visualize relationships',
            ]}
          />
          {(!includeExternal || !includeUnresolved) && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleReset}
                className="cursor-pointer rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] hover:bg-[#A94C31]"
              >
                Reset Visibility Filters
              </button>
            </div>
          )}
        </div>
      ) : (
        /* State 8: Live Interactive Graph */
        <div className="space-y-6">
          {/* Graph Summary Metrics Strip */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: 'Files Scanned', value: String(graphData.files_scanned) },
              {
                label: 'Internal Files',
                value: String(graphData.internal_nodes_count),
              },
              {
                label: 'External Packages',
                value: String(graphData.external_nodes_count),
              },
              {
                label: 'Total Edges',
                value: String(graphData.total_edges_count),
              },
              {
                label: 'Circular Cycles',
                value: String(circularDependencies.length),
              },
              {
                label: 'Snapshot SHA',
                value: graphData.head_sha ? graphData.head_sha.slice(0, 8) : 'HEAD',
              },
            ].map((item) => (
              <div
                key={item.label}
                className="border border-[#D8D4C8] bg-[#EAE7DC]/55 px-3.5 py-2.5"
              >
                <span className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase">
                  {item.label}
                </span>
                <span className="mt-1 block font-[var(--font-mono-code)] text-[15px] font-medium text-[#191A17]">
                  {item.value}
                </span>
              </div>
            ))}
          </div>

          {graphData.truncated && (
            <div className="border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-2.5 font-[var(--font-mono-label)] text-[11px] text-[#9A631A]">
              Large repository safeguard active: displaying top{' '}
              {graphData.nodes.length} high-connectivity nodes and{' '}
              {graphData.edges.length} edges to keep the graph responsive.
            </div>
          )}

          {searchQuery.trim() && matchedSearchIds.size === 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-2.5 font-[var(--font-mono-label)] text-[11px] text-[#9A631A]">
              <span>
                No modules in the active filter match "{searchQuery.trim()}".
              </span>
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="cursor-pointer underline hover:text-[#191A17]"
              >
                Clear search
              </button>
            </div>
          )}

          {filteredNodes.length === 0 ? (
            <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center">
              <p className="font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
                No modules match the active language or hub filter.
              </p>
              <button
                type="button"
                onClick={handleReset}
                className="mt-4 cursor-pointer rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] hover:bg-[#A94C31]"
              >
                Reset Filters
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
              <div className="xl:col-span-8">
                <GraphRenderErrorBoundary
                  key={`${selectedRepo.id}-${languageFilter}-${hubsOnly ? '1' : '0'}-${visibleNodeCap}`}
                  onResetView={handleReset}
                >
                  <DependencyGraphCanvas
                    layout={graphLayout}
                    edges={visibleEdges}
                    selectedNodeId={selectedNode?.id ?? ''}
                    onSelectNode={(nodeId) =>
                      setManualSelection({
                        repoId: selectedRepo.id,
                        param: fileParam,
                        nodeId,
                      })
                    }
                    incomingIds={reachability.incomingIds}
                    outgoingIds={reachability.outgoingIds}
                    incomingEdgeIds={reachability.incomingEdgeIds}
                    outgoingEdgeIds={reachability.outgoingEdgeIds}
                    allRelatedIds={reachability.allRelatedIds}
                    relatedEdgeIds={reachability.relatedEdgeIds}
                    matchedSearchIds={matchedSearchIds}
                    hasSearchQuery={searchQuery.trim().length > 0}
                    zoom={zoom}
                    pan={pan}
                    onChangePan={setPan}
                    onWheelZoom={(delta) =>
                      setZoom((z) =>
                        Math.min(
                          2.5,
                          Math.max(0.5, Number((z + delta).toFixed(2))),
                        ),
                      )
                    }
                    isViewCapped={isViewCapped}
                    totalMatchingNodes={filteredNodes.length}
                    onLoadMoreNodes={() => setVisibleNodeCap((cap) => cap + 60)}
                    circularCount={circularDependencies.length}
                  />
                </GraphRenderErrorBoundary>
              </div>

              <div className="xl:col-span-4">
                <DependencyInspector
                  selectedNode={selectedNode}
                  incomingNodes={incomingNodes}
                  outgoingNodes={outgoingNodes}
                  edges={visibleEdges}
                  circularDependencies={circularDependencies}
                  isHub={
                    selectedNode !== null &&
                    selectedNode.node_kind === 'internal_file' &&
                    selectedNode.dependency_count >= hubThreshold
                  }
                  onSelectNode={(nodeId) =>
                    setManualSelection({
                      repoId: selectedRepo.id,
                      param: fileParam,
                      nodeId,
                    })
                  }
                />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
