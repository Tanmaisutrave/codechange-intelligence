import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '../../components/app/PageHeader';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { DependencyControls } from '../../components/dependencies/DependencyControls';
import { DependencyGraphCanvas } from '../../components/dependencies/DependencyGraphCanvas';
import { DependencyInspector } from '../../components/dependencies/DependencyInspector';
import { DEMO_REPOSITORIES } from '../../data/appShellData';
import type { RiskTier } from '../../data/dashboardData';
import {
  computeReachableIds,
  DEMO_DEPENDENCY_EDGES,
  DEMO_DEPENDENCY_NODES,
} from '../../data/dependencyData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function DependencyGraphPage() {
  const { selectedRepo, setSelectedRepo } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const fileParam = searchParams.get('file');

  const clearFileParam = () => {
    if (fileParam) {
      setSearchParams({}, { replace: true });
    }
  };

  const [searchQuery, setSearchQuery] = useState('');
  const [riskFilter, setRiskFilter] = useState<'All' | RiskTier>('All');
  const [depth, setDepth] = useState<1 | 2>(1);
  const [zoom, setZoom] = useState(1);
  const [manualSelection, setManualSelection] = useState<{
    repoId: string;
    param: string | null;
    nodeId: string;
  } | null>(null);

  const paramMatchedNode = useMemo(() => {
    if (!fileParam) return null;
    return (
      DEMO_DEPENDENCY_NODES.find(
        (n) => n.filePath === fileParam || n.fileName === fileParam,
      ) ?? null
    );
  }, [fileParam]);

  const effectiveRepoId =
    paramMatchedNode && !manualSelection ? paramMatchedNode.repoId : selectedRepo.id;

  const repoNodes = useMemo(() => {
    return DEMO_DEPENDENCY_NODES.filter((n) => {
      if (n.repoId !== effectiveRepoId) return false;
      if (riskFilter !== 'All' && n.riskTier !== riskFilter) return false;
      return true;
    });
  }, [effectiveRepoId, riskFilter]);

  const repoEdges = useMemo(() => {
    const visibleNodeIds = new Set(repoNodes.map((n) => n.id));
    return DEMO_DEPENDENCY_EDGES.filter(
      (e) =>
        e.repoId === effectiveRepoId &&
        visibleNodeIds.has(e.from) &&
        visibleNodeIds.has(e.to),
    );
  }, [effectiveRepoId, repoNodes]);

  const matchedSearchIds = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return new Set<string>();
    return new Set(
      repoNodes
        .filter(
          (n) =>
            n.fileName.toLowerCase().includes(q) ||
            n.filePath.toLowerCase().includes(q) ||
            n.layer.toLowerCase().includes(q),
        )
        .map((n) => n.id),
    );
  }, [repoNodes, searchQuery]);

  const selectedNode = useMemo(() => {
    const preferredId =
      manualSelection &&
      manualSelection.repoId === effectiveRepoId &&
      manualSelection.param === fileParam
        ? manualSelection.nodeId
        : paramMatchedNode?.repoId === effectiveRepoId
          ? paramMatchedNode.id
          : null;

    if (preferredId) {
      const found = repoNodes.find((n) => n.id === preferredId);
      if (found) return found;
    }
    return repoNodes[0] ?? null;
  }, [effectiveRepoId, fileParam, manualSelection, paramMatchedNode, repoNodes]);

  const reachability = useMemo(() => {
    if (!selectedNode) {
      return {
        incomingIds: new Set<string>(),
        outgoingIds: new Set<string>(),
        allRelatedIds: new Set<string>(),
        relatedEdgeIds: new Set<string>(),
      };
    }
    return computeReachableIds(selectedNode.id, repoEdges, depth);
  }, [depth, repoEdges, selectedNode]);

  const incomingNodes = useMemo(
    () => repoNodes.filter((n) => reachability.incomingIds.has(n.id)),
    [reachability.incomingIds, repoNodes],
  );

  const outgoingNodes = useMemo(
    () => repoNodes.filter((n) => reachability.outgoingIds.has(n.id)),
    [reachability.outgoingIds, repoNodes],
  );

  const handleReset = () => {
    clearFileParam();
    setSearchQuery('');
    setRiskFilter('All');
    setDepth(1);
    setZoom(1);
    setManualSelection(null);
  };

  return (
    <div className="space-y-8">
      <PageHeader
        index="04"
        label="Blast Radius Topology"
        title="Dependency Intelligence"
        description="Understand how code relationships influence change risk."
        badge={
          <span className="border border-[#D99442]/50 bg-[#D99442]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#9A631A] uppercase">
            DEMO DATA · Simulated Call Graph
          </span>
        }
      />

      <DemoDataNotice lastRefreshedLabel="DEMO DATA — Illustrative dependency topology (not a live AST graph API)" />

      <DependencyControls
        repositories={DEMO_REPOSITORIES}
        selectedRepo={
          DEMO_REPOSITORIES.find((r) => r.id === effectiveRepoId) ?? selectedRepo
        }
        onSelectRepo={(repo) => {
          clearFileParam();
          setManualSelection(null);
          setSelectedRepo(repo);
        }}
        searchQuery={searchQuery}
        onChangeSearch={setSearchQuery}
        riskFilter={riskFilter}
        onChangeRiskFilter={setRiskFilter}
        depth={depth}
        onChangeDepth={setDepth}
        zoom={zoom}
        onZoomIn={() => setZoom((z) => Math.min(1.4, Number((z + 0.15).toFixed(2))))}
        onZoomOut={() => setZoom((z) => Math.max(0.85, Number((z - 0.15).toFixed(2))))}
        onReset={handleReset}
      />

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <DependencyGraphCanvas
            nodes={repoNodes}
            edges={repoEdges}
            selectedNodeId={selectedNode?.id ?? ''}
            onSelectNode={(nodeId) =>
              setManualSelection({
                repoId: effectiveRepoId,
                param: fileParam,
                nodeId,
              })
            }
            incomingIds={reachability.incomingIds}
            outgoingIds={reachability.outgoingIds}
            allRelatedIds={reachability.allRelatedIds}
            relatedEdgeIds={reachability.relatedEdgeIds}
            matchedSearchIds={matchedSearchIds}
            hasSearchQuery={searchQuery.trim().length > 0}
            zoom={zoom}
          />
        </div>

        <div className="xl:col-span-4">
          <DependencyInspector
            selectedNode={selectedNode}
            incomingNodes={incomingNodes}
            outgoingNodes={outgoingNodes}
            onSelectNode={(nodeId) =>
              setManualSelection({
                repoId: effectiveRepoId,
                param: fileParam,
                nodeId,
              })
            }
          />
        </div>
      </div>
    </div>
  );
}
