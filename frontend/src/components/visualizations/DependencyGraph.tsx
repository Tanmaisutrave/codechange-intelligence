import { useState } from 'react';
import { FEATURE_GRAPH_EDGES, FEATURE_GRAPH_NODES } from '../../data/marketingData';

interface DependencyGraphProps {
  dark?: boolean;
}

const RISK_STROKE = {
  high: '#D95749',
  medium: '#D99442',
  low: '#72947B',
};

export function DependencyGraph({ dark = true }: DependencyGraphProps) {
  const [activeNodeId, setActiveNodeId] = useState<string>('token');
  const activeNode =
    FEATURE_GRAPH_NODES.find((node) => node.id === activeNodeId) ??
    FEATURE_GRAPH_NODES[0];

  const connectedCount = FEATURE_GRAPH_EDGES.filter(
    (edge) => edge.from === activeNode.id || edge.to === activeNode.id,
  ).length;

  return (
    <div className="w-full">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <span
          className={`font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] uppercase ${
            dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
          }`}
        >
          Interactive Module Graph
        </span>
        <span className="font-[var(--font-mono-label)] text-[10px] text-[#C65E3D]">
          Click node to trace impact
        </span>
      </div>

      <div
        className={`border p-3 ${
          dark ? 'border-[#31322C] bg-[#141512]' : 'border-[#D8D4C8] bg-[#F3F1E8]'
        }`}
      >
        <svg
          viewBox="0 0 326 124"
          className="h-32 w-full"
          role="img"
          aria-label="Interactive dependency graph showing connections between modified auth modules"
        >
          {FEATURE_GRAPH_EDGES.map((edge) => {
            const from = FEATURE_GRAPH_NODES.find((n) => n.id === edge.from);
            const to = FEATURE_GRAPH_NODES.find((n) => n.id === edge.to);
            if (!from || !to) return null;

            const isConnected =
              edge.from === activeNode.id || edge.to === activeNode.id;

            return (
              <line
                key={`${edge.from}-${edge.to}`}
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                stroke={
                  isConnected
                    ? '#C65E3D'
                    : edge.critical
                      ? '#55564D'
                      : dark
                        ? '#2E2F29'
                        : '#D8D4C8'
                }
                strokeWidth={isConnected ? 1.8 : 1}
                strokeDasharray={isConnected ? undefined : '3 3'}
              />
            );
          })}

          {FEATURE_GRAPH_NODES.map((node) => {
            const isSelected = node.id === activeNode.id;
            const stroke = RISK_STROKE[node.risk];
            return (
              <g
                key={node.id}
                role="button"
                tabIndex={0}
                aria-label={`Inspect ${node.label} (${node.role})`}
                onClick={() => setActiveNodeId(node.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setActiveNodeId(node.id);
                  }
                }}
                className="cursor-pointer focus:outline-none"
              >
                {isSelected && (
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r="11"
                    fill="none"
                    stroke="#C65E3D"
                    strokeWidth="1"
                    strokeOpacity="0.55"
                  />
                )}
                <circle
                  cx={node.x}
                  cy={node.y}
                  r="6.5"
                  fill={dark ? '#1B1C19' : '#F3F1E8'}
                  stroke={stroke}
                  strokeWidth={isSelected ? 2 : 1.5}
                />
                <circle cx={node.x} cy={node.y} r="2.2" fill={stroke} />
                <text
                  x={node.x}
                  y={node.y + 18}
                  textAnchor="middle"
                  fill={
                    isSelected
                      ? dark
                        ? '#F3F1E8'
                        : '#191A17'
                      : dark
                        ? '#A8A69E'
                        : '#77766F'
                  }
                  fontSize="8.5"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {node.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div
        className={`mt-2.5 flex flex-wrap items-center justify-between gap-2 border px-3 py-2 font-[var(--font-mono-label)] text-[10.5px] ${
          dark
            ? 'border-[#31322C] bg-[#20211D] text-[#D8D4C8]'
            : 'border-[#D8D4C8] bg-[#EAE7DC]/60 text-[#191A17]'
        }`}
      >
        <span>
          <strong className="font-medium text-[#C65E3D]">{activeNode.label}</strong>{' '}
          · {activeNode.role}
        </span>
        <span className="text-[#77766F]">
          {connectedCount} linked edge{connectedCount === 1 ? '' : 's'}
        </span>
      </div>
    </div>
  );
}
