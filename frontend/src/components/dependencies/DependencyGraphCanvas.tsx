import {
  DEPENDENCY_TIER_COLORS,
  type DependencyEdgeRecord,
  type DependencyNodeRecord,
} from '../../data/dependencyData';

interface DependencyGraphCanvasProps {
  nodes: DependencyNodeRecord[];
  edges: DependencyEdgeRecord[];
  selectedNodeId: string;
  onSelectNode: (nodeId: string) => void;
  incomingIds: Set<string>;
  outgoingIds: Set<string>;
  allRelatedIds: Set<string>;
  relatedEdgeIds: Set<string>;
  matchedSearchIds: Set<string>;
  hasSearchQuery: boolean;
  zoom: number;
}

export function DependencyGraphCanvas({
  nodes,
  edges,
  selectedNodeId,
  onSelectNode,
  incomingIds,
  outgoingIds,
  allRelatedIds,
  relatedEdgeIds,
  matchedSearchIds,
  hasSearchQuery,
  zoom,
}: DependencyGraphCanvasProps) {
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  const getDependencyCount = (nodeId: string) =>
    edges.filter((e) => e.from === nodeId || e.to === nodeId).length;

  return (
    <section
      aria-label="Interactive module dependency graph"
      className="border border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]"
    >
      {/* Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] bg-[#141512] px-4 py-3">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Module Topology · Click Node to Trace Blast Radius
        </span>

        <div className="flex flex-wrap items-center gap-3 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#D95749]" /> Critical
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#D99442]" /> High
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#C6A95D]" /> Medium
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#72947B]" /> Low
          </span>
        </div>
      </div>

      {/* Independent Scrollable Graph Viewport */}
      <div className="obsidian-grid-bg overflow-x-auto p-3 sm:p-5">
        <div
          className="mx-auto min-w-[680px] transition-transform duration-150 origin-top-left"
          style={{ width: `${Math.round(zoom * 100)}%` }}
        >
          <svg
            viewBox="0 0 840 400"
            className="h-[370px] w-full select-none"
            role="img"
            aria-label="Dependency graph showing repository modules and relationships"
          >
            <defs>
              <marker
                id="dep-arrow-active"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="5"
                markerHeight="5"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#C65E3D" />
              </marker>
              <marker
                id="dep-arrow-muted"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="5"
                markerHeight="5"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#4A4B43" />
              </marker>
            </defs>

            {/* Connecting Edges */}
            {edges.map((edge) => {
              const fromNode = nodeMap.get(edge.from);
              const toNode = nodeMap.get(edge.to);
              if (!fromNode || !toNode) return null;

              const isRelated = relatedEdgeIds.has(edge.id);
              const dx = toNode.x - fromNode.x;
              const dy = toNode.y - fromNode.y;
              const len = Math.hypot(dx, dy) || 1;
              const offset = 30;
              const x1 = fromNode.x + (dx / len) * offset;
              const y1 = fromNode.y + (dy / len) * offset;
              const x2 = toNode.x - (dx / len) * offset;
              const y2 = toNode.y - (dy / len) * offset;

              const midX = (x1 + x2) / 2;
              const midY = (y1 + y2) / 2;

              return (
                <g key={edge.id} opacity={isRelated ? 1 : 0.22}>
                  <line
                    x1={x1}
                    y1={y1}
                    x2={x2}
                    y2={y2}
                    stroke={isRelated ? '#C65E3D' : '#4A4B43'}
                    strokeWidth={isRelated ? 1.9 : 1.1}
                    strokeDasharray={edge.relationship === 'verifies' ? '4 4' : undefined}
                    markerEnd={
                      isRelated
                        ? 'url(#dep-arrow-active)'
                        : 'url(#dep-arrow-muted)'
                    }
                  />
                  {isRelated && (
                    <g>
                      <rect
                        x={midX - 24}
                        y={midY - 9}
                        width="48"
                        height="16"
                        rx="2"
                        fill="#141512"
                        stroke="#31322C"
                      />
                      <text
                        x={midX}
                        y={midY + 2}
                        textAnchor="middle"
                        fill="#D8D4C8"
                        fontSize="8.5"
                        fontFamily="IBM Plex Mono, monospace"
                      >
                        {edge.relationship}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}

            {/* Module Nodes */}
            {nodes.map((node) => {
              const isSelected = node.id === selectedNodeId;
              const isIncoming = incomingIds.has(node.id);
              const isOutgoing = outgoingIds.has(node.id);
              const isRelated = allRelatedIds.has(node.id);
              const isSearchHit = hasSearchQuery && matchedSearchIds.has(node.id);
              const dimmed =
                (!isRelated && !isSearchHit) ||
                (hasSearchQuery && !isSearchHit && !isSelected);

              const tierColor = DEPENDENCY_TIER_COLORS[node.riskTier];
              const depCount = getDependencyCount(node.id);
              const roleBadge = isSelected
                ? 'SELECTED'
                : isIncoming
                  ? 'CALLER'
                  : isOutgoing
                    ? 'DEPENDS ON'
                    : node.layer.toUpperCase();

              return (
                <g
                  key={node.id}
                  role="button"
                  tabIndex={0}
                  aria-label={`${node.fileName}, Risk ${node.riskScore}, ${node.riskTier}, ${depCount} dependencies`}
                  onClick={() => onSelectNode(node.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      onSelectNode(node.id);
                    }
                  }}
                  opacity={dimmed ? 0.3 : 1}
                  className="cursor-pointer focus:outline-none"
                >
                  {(isSelected || isSearchHit) && (
                    <rect
                      x={node.x - 76}
                      y={node.y - 34}
                      width="152"
                      height="68"
                      rx="3"
                      fill="none"
                      stroke={isSearchHit && !isSelected ? '#D99442' : '#C65E3D'}
                      strokeWidth="1.5"
                      strokeDasharray={isSearchHit && !isSelected ? '4 3' : undefined}
                    />
                  )}

                  <rect
                    x={node.x - 70}
                    y={node.y - 28}
                    width="140"
                    height="56"
                    rx="2"
                    fill={isSelected ? '#262722' : '#161714'}
                    stroke={isSelected ? '#C65E3D' : tierColor}
                    strokeWidth={isSelected ? 1.8 : 1.2}
                  />

                  {/* Top Accent Strip */}
                  <rect
                    x={node.x - 70}
                    y={node.y - 28}
                    width="140"
                    height="3"
                    fill={tierColor}
                  />

                  <text
                    x={node.x - 60}
                    y={node.y - 10}
                    fill="#A8A69E"
                    fontSize="8"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {roleBadge}
                  </text>

                  <text
                    x={node.x + 60}
                    y={node.y - 10}
                    textAnchor="end"
                    fill={tierColor}
                    fontSize="9"
                    fontWeight="600"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {node.riskScore} · {node.riskTier.slice(0, 4).toUpperCase()}
                  </text>

                  <text
                    x={node.x - 60}
                    y={node.y + 7}
                    fill="#F3F1E8"
                    fontSize="10.5"
                    fontWeight="500"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {node.fileName.length > 18
                      ? `${node.fileName.slice(0, 16)}…`
                      : node.fileName}
                  </text>

                  <text
                    x={node.x - 60}
                    y={node.y + 20}
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {depCount} link{depCount === 1 ? '' : 's'}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      {/* Sub-footer relationship hint */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#31322C] bg-[#141512] px-4 py-2.5 font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
        <span>
          Highlighted: {allRelatedIds.size} connected node
          {allRelatedIds.size === 1 ? '' : 's'} ({incomingIds.size} incoming ·{' '}
          {outgoingIds.size} outgoing)
        </span>
        <span>Illustrative static dependency model</span>
      </div>
    </section>
  );
}
