import { ArrowRight, GitCommit, Layers, Repeat } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { DependencyGraphEdge, DependencyGraphNode } from '../../types/api';
import { getNodeAccentColor } from '../../utils/dependencyGraphLayout';

interface DependencyInspectorProps {
  selectedNode: DependencyGraphNode | null;
  incomingNodes: DependencyGraphNode[];
  outgoingNodes: DependencyGraphNode[];
  edges: DependencyGraphEdge[];
  circularDependencies: string[][];
  isHub: boolean;
  onSelectNode: (nodeId: string) => void;
}

function formatNodeKindLabel(kind: DependencyGraphNode['node_kind']): string {
  if (kind === 'internal_file') return 'Internal File';
  if (kind === 'external_package') return 'External Package';
  return 'Unresolved Import';
}

export function DependencyInspector({
  selectedNode,
  incomingNodes,
  outgoingNodes,
  edges,
  circularDependencies,
  isHub,
  onSelectNode,
}: DependencyInspectorProps) {
  if (!selectedNode) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        Select a node or reset filters to inspect file-level dependencies.
      </div>
    );
  }

  const accentColor = getNodeAccentColor(selectedNode);
  const incomingEdgeBySource = new Map<string, DependencyGraphEdge>();
  const outgoingEdgeByTarget = new Map<string, DependencyGraphEdge>();
  for (const e of edges) {
    if (e.target === selectedNode.id) incomingEdgeBySource.set(e.source, e);
    if (e.source === selectedNode.id) outgoingEdgeByTarget.set(e.target, e);
  }

  const nodeCycles =
    selectedNode.node_kind === 'internal_file'
      ? circularDependencies.filter((cyc) => cyc.includes(selectedNode.file_path))
      : [];

  return (
    <aside
      aria-label="Selected module inspector"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      {/* Header */}
      <div className="border-b border-[#D8D4C8] pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Selected Node Inspector
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {isHub && (
              <span className="border border-[#D99442]/50 bg-[#D99442]/12 px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#9A631A] uppercase">
                High-Degree Hub
              </span>
            )}
            <span
              className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
              style={{
                color: accentColor,
                borderColor: `${accentColor}66`,
                backgroundColor: `${accentColor}14`,
              }}
            >
              {selectedNode.dependency_count} dep
              {selectedNode.dependency_count === 1 ? '' : 's'} · {selectedNode.language}
            </span>
          </div>
        </div>

        <p className="mt-2 break-all font-[var(--font-mono-code)] text-[13.5px] font-medium text-[#191A17]">
          {selectedNode.file_path}
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            {formatNodeKindLabel(selectedNode.node_kind)} · Type: {selectedNode.file_type}
          </span>
          {selectedNode.node_kind === 'internal_file' && (
            <Link
              to="/app/commits"
              className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:text-[#A94C31]"
            >
              <GitCommit className="h-3 w-3" />
              <span>Commit Intelligence</span>
              <ArrowRight className="h-3 w-3" />
            </Link>
          )}
        </div>
      </div>

      {/* Dependency Summary */}
      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
            <Layers className="h-3.5 w-3.5 text-[#C65E3D]" />
            <span>Dependency Footprint</span>
          </span>
          <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
            {selectedNode.dependency_count} total link
            {selectedNode.dependency_count === 1 ? '' : 's'}
          </span>
        </div>
        <p className="mt-2 text-[13px] leading-relaxed text-[#77766F]">
          <code className="text-[#191A17]">{selectedNode.file_name}</code> is imported by{' '}
          <strong className="text-[#191A17]">{selectedNode.incoming_count}</strong>{' '}
          incoming caller{selectedNode.incoming_count === 1 ? '' : 's'} and imports{' '}
          <strong className="text-[#191A17]">{selectedNode.outgoing_count}</strong>{' '}
          outgoing target{selectedNode.outgoing_count === 1 ? '' : 's'}.
        </p>
      </div>

      {/* Circular Dependencies Warning (when applicable) */}
      {nodeCycles.length > 0 && (
        <div className="border border-[#D95749]/45 bg-[#D95749]/8 p-4">
          <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#B83B2E] uppercase">
            <Repeat className="h-3.5 w-3.5" />
            <span>
              Circular Dependency Group ({nodeCycles.length})
            </span>
          </span>
          <div className="mt-2 space-y-2">
            {nodeCycles.map((cycle, idx) => (
              <div key={cycle.join('->') || idx} className="flex flex-wrap gap-1.5">
                {cycle.map((filePath) => (
                  <button
                    key={filePath}
                    type="button"
                    onClick={() => onSelectNode(`file:${filePath}`)}
                    className="cursor-pointer border border-[#D95749]/35 bg-[#F3F1E8] px-2 py-0.5 font-[var(--font-mono-code)] text-[10.5px] text-[#191A17] hover:border-[#C65E3D]"
                  >
                    {filePath}
                  </button>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Incoming & Outgoing Dependencies */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-1">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Incoming Callers ({incomingNodes.length})
          </span>
          <div className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-0.5">
            {incomingNodes.length === 0 ? (
              <p className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                None within current depth
              </p>
            ) : (
              incomingNodes.map((n) => {
                const edge = incomingEdgeBySource.get(n.id);
                return (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => onSelectNode(n.id)}
                    className="flex w-full cursor-pointer items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-2.5 py-1.5 text-left font-[var(--font-mono-code)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
                  >
                    <span className="min-w-0 truncate" title={n.file_path}>
                      {n.file_name}
                    </span>
                    <span className="shrink-0 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                      {edge ? edge.dependency_type : n.language} · {n.dependency_count}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Outgoing Dependencies ({outgoingNodes.length})
          </span>
          <div className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-0.5">
            {outgoingNodes.length === 0 ? (
              <p className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                Leaf module (0 outgoing)
              </p>
            ) : (
              outgoingNodes.map((n) => {
                const edge = outgoingEdgeByTarget.get(n.id);
                return (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => onSelectNode(n.id)}
                    className="flex w-full cursor-pointer items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-2.5 py-1.5 text-left font-[var(--font-mono-code)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
                  >
                    <span className="min-w-0 truncate" title={edge?.raw_specifier ?? n.file_path}>
                      {n.file_name}
                    </span>
                    <span className="shrink-0 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                      {edge ? `${edge.dependency_type} · ${edge.resolution_status}` : n.language}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}
