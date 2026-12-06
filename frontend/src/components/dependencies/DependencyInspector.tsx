import { ArrowRight, GitCommit, Layers, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  DEPENDENCY_TIER_COLORS,
  type DependencyNodeRecord,
} from '../../data/dependencyData';

interface DependencyInspectorProps {
  selectedNode: DependencyNodeRecord | null;
  incomingNodes: DependencyNodeRecord[];
  outgoingNodes: DependencyNodeRecord[];
  onSelectNode: (nodeId: string) => void;
}

export function DependencyInspector({
  selectedNode,
  incomingNodes,
  outgoingNodes,
  onSelectNode,
}: DependencyInspectorProps) {
  if (!selectedNode) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        No modules match the active filter. Reset filters to inspect the graph.
      </div>
    );
  }

  const tierColor = DEPENDENCY_TIER_COLORS[selectedNode.riskTier];
  const impactedCount = incomingNodes.length + outgoingNodes.length;

  return (
    <aside
      aria-label="Selected module inspector"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      {/* Header */}
      <div className="border-b border-[#D8D4C8] pb-4">
        <div className="flex items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Selected Node Inspector
          </span>
          <span
            className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
            style={{
              color: tierColor,
              borderColor: `${tierColor}66`,
              backgroundColor: `${tierColor}14`,
            }}
          >
            {selectedNode.riskScore}/100 · {selectedNode.riskTier}
          </span>
        </div>

        <p className="mt-2 break-all font-[var(--font-mono-code)] text-[13.5px] font-medium text-[#191A17]">
          {selectedNode.filePath}
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            Layer: {selectedNode.layer}
          </span>
          <Link
            to={`/app/files?file=${encodeURIComponent(selectedNode.filePath)}`}
            className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:text-[#A94C31]"
          >
            <span>Open File Risk</span>
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </div>

      {/* Blast Radius / Impact Analysis Summary */}
      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
            <Layers className="h-3.5 w-3.5 text-[#C65E3D]" />
            <span>Impact Analysis</span>
          </span>
          <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
            {impactedCount} module{impactedCount === 1 ? '' : 's'} linked
          </span>
        </div>
        <p className="mt-2 text-[13px] leading-relaxed text-[#77766F]">
          Modifying <code className="text-[#191A17]">{selectedNode.fileName}</code>{' '}
          directly touches <strong className="text-[#191A17]">{incomingNodes.length}</strong>{' '}
          upstream caller{incomingNodes.length === 1 ? '' : 's'} and relies on{' '}
          <strong className="text-[#191A17]">{outgoingNodes.length}</strong>{' '}
          downstream dependenc{outgoingNodes.length === 1 ? 'y' : 'ies'}.
        </p>
      </div>

      {/* Incoming & Outgoing Dependencies */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Incoming Callers ({incomingNodes.length})
          </span>
          <div className="mt-2 space-y-1.5">
            {incomingNodes.length === 0 ? (
              <p className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                None within current depth
              </p>
            ) : (
              incomingNodes.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => onSelectNode(n.id)}
                  className="flex w-full cursor-pointer items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-2.5 py-1.5 text-left font-[var(--font-mono-code)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
                >
                  <span className="truncate">{n.fileName}</span>
                  <span
                    className="shrink-0 font-[var(--font-mono-label)] text-[10px]"
                    style={{ color: DEPENDENCY_TIER_COLORS[n.riskTier] }}
                  >
                    {n.riskScore}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Outgoing Dependencies ({outgoingNodes.length})
          </span>
          <div className="mt-2 space-y-1.5">
            {outgoingNodes.length === 0 ? (
              <p className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                Leaf module (0 outgoing)
              </p>
            ) : (
              outgoingNodes.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => onSelectNode(n.id)}
                  className="flex w-full cursor-pointer items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-2.5 py-1.5 text-left font-[var(--font-mono-code)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
                >
                  <span className="truncate">{n.fileName}</span>
                  <span
                    className="shrink-0 font-[var(--font-mono-label)] text-[10px]"
                    style={{ color: DEPENDENCY_TIER_COLORS[n.riskTier] }}
                  >
                    {n.riskScore}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Risk Explanation */}
      <div className="border-t border-[#D8D4C8] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
          Risk Rationale
        </span>
        <p className="mt-1.5 text-[13px] leading-relaxed text-[#191A17]">
          {selectedNode.riskExplanation}
        </p>
      </div>

      {/* Related Commits */}
      <div className="border-t border-[#D8D4C8] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
          Related Commits
        </span>
        <div className="mt-2 flex flex-wrap gap-2">
          {selectedNode.relatedCommits.map((hash) => (
            <Link
              key={hash}
              to={`/app/commits?commit=${hash}`}
              className="inline-flex items-center gap-1.5 border border-[#D8D4C8] bg-[#EAE7DC]/45 px-2.5 py-1 font-[var(--font-mono-code)] text-[11px] text-[#C65E3D] hover:border-[#C65E3D]"
            >
              <GitCommit className="h-3 w-3" />
              <span>{hash}</span>
            </Link>
          ))}
        </div>
      </div>

      {/* Recommended Tests */}
      <div className="border-t border-[#D8D4C8] pt-4">
        <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
          <ShieldAlert className="h-3.5 w-3.5 text-[#D99442]" />
          <span>Recommended Tests</span>
        </span>
        <ul className="mt-2 space-y-1.5 text-[12.5px] text-[#77766F]">
          {selectedNode.recommendedTests.map((t) => (
            <li key={t} className="flex items-start gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#C65E3D]" />
              <span>{t}</span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
