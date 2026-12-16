import { useRef, useState } from 'react';
import type { PointerEvent as ReactPointerEvent, WheelEvent as ReactWheelEvent } from 'react';
import type { DependencyGraphEdge } from '../../types/api';
import {
  type ComputedGraphLayout,
  getNodeAccentColor,
} from '../../utils/dependencyGraphLayout';

interface DependencyGraphCanvasProps {
  layout: ComputedGraphLayout;
  edges: DependencyGraphEdge[];
  selectedNodeId: string;
  onSelectNode: (nodeId: string) => void;
  incomingIds: Set<string>;
  outgoingIds: Set<string>;
  incomingEdgeIds: Set<string>;
  outgoingEdgeIds: Set<string>;
  allRelatedIds: Set<string>;
  relatedEdgeIds: Set<string>;
  matchedSearchIds: Set<string>;
  hasSearchQuery: boolean;
  zoom: number;
  pan: { x: number; y: number };
  onChangePan: (next: { x: number; y: number }) => void;
  onWheelZoom?: (delta: number) => void;
  isViewCapped: boolean;
  totalMatchingNodes: number;
  onLoadMoreNodes?: () => void;
  circularCount: number;
}

function buildEdgePath(
  sx: number,
  sy: number,
  tx: number,
  ty: number,
  nodeWidth: number,
  nodeHeight: number,
  isSelfLoop: boolean,
  isBidirectional: boolean,
): { path: string; labelX: number; labelY: number } {
  if (isSelfLoop) {
    const topY = sy - nodeHeight / 2;
    const path = `M ${sx - 18} ${topY} C ${sx - 28} ${topY - 46}, ${sx + 28} ${topY - 46}, ${sx + 18} ${topY}`;
    return { path, labelX: sx, labelY: topY - 40 };
  }

  const dx = tx - sx;
  const dy = ty - sy;
  const dist = Math.hypot(dx, dy) || 1;
  const offsetX = Math.min(nodeWidth / 2 - 4, Math.abs((dx / dist) * (nodeWidth / 2)));
  const offsetY = Math.min(nodeHeight / 2 - 4, Math.abs((dy / dist) * (nodeHeight / 2)));
  const signX = dx >= 0 ? 1 : -1;
  const signY = dy >= 0 ? 1 : -1;

  const startX = sx + signX * (Math.abs(dx) > Math.abs(dy) ? nodeWidth / 2 : offsetX * 0.45);
  const startY = sy + signY * (Math.abs(dy) >= Math.abs(dx) ? nodeHeight / 2 : offsetY * 0.45);
  const endX = tx - signX * (Math.abs(dx) > Math.abs(dy) ? nodeWidth / 2 : offsetX * 0.45);
  const endY = ty - signY * (Math.abs(dy) >= Math.abs(dx) ? nodeHeight / 2 : offsetY * 0.45);

  const midX = (startX + endX) / 2;
  const midY = (startY + endY) / 2;

  if (!isBidirectional) {
    return {
      path: `M ${startX.toFixed(1)} ${startY.toFixed(1)} L ${endX.toFixed(1)} ${endY.toFixed(1)}`,
      labelX: midX,
      labelY: midY,
    };
  }

  // Offset control point along unit normal so A->B and B->A arrows separate cleanly
  const nx = -dy / dist;
  const ny = dx / dist;
  const curveOffset = 26;
  const cx = midX + nx * curveOffset;
  const cy = midY + ny * curveOffset;
  const labelX = 0.25 * startX + 0.5 * cx + 0.25 * endX;
  const labelY = 0.25 * startY + 0.5 * cy + 0.25 * endY;

  return {
    path: `M ${startX.toFixed(1)} ${startY.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${endX.toFixed(1)} ${endY.toFixed(1)}`,
    labelX,
    labelY,
  };
}

export function DependencyGraphCanvas({
  layout,
  edges,
  selectedNodeId,
  onSelectNode,
  incomingIds,
  outgoingIds,
  incomingEdgeIds,
  outgoingEdgeIds,
  allRelatedIds,
  relatedEdgeIds,
  matchedSearchIds,
  hasSearchQuery,
  zoom,
  pan,
  onChangePan,
  onWheelZoom,
  isViewCapped,
  totalMatchingNodes,
  onLoadMoreNodes,
  circularCount,
}: DependencyGraphCanvasProps) {
  const { positionedNodes, positionMap, bidirectionalEdgeKeys, worldWidth, worldHeight } = layout;

  const [isDragging, setIsDragging] = useState(false);
  const dragStateRef = useRef<{
    pointerId: number;
    startClientX: number;
    startClientY: number;
    startPanX: number;
    startPanY: number;
    moved: boolean;
  } | null>(null);
  const suppressNextClickRef = useRef(false);

  const handlePointerDown = (e: ReactPointerEvent<SVGSVGElement>) => {
    if (e.button !== 0) return;
    // Let clicks on node buttons pass through cleanly unless the pointer actually drags
    dragStateRef.current = {
      pointerId: e.pointerId,
      startClientX: e.clientX,
      startClientY: e.clientY,
      startPanX: pan.x,
      startPanY: pan.y,
      moved: false,
    };
    setIsDragging(false);
  };

  const handlePointerMove = (e: ReactPointerEvent<SVGSVGElement>) => {
    const drag = dragStateRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    const dx = e.clientX - drag.startClientX;
    const dy = e.clientY - drag.startClientY;
    if (!drag.moved && Math.hypot(dx, dy) > 4) {
      drag.moved = true;
      setIsDragging(true);
    }
    if (drag.moved) {
      const factor = 1 / Math.max(0.5, zoom);
      onChangePan({
        x: Math.round(drag.startPanX + dx * factor),
        y: Math.round(drag.startPanY + dy * factor),
      });
    }
  };

  const handlePointerUp = () => {
    if (dragStateRef.current?.moved) {
      suppressNextClickRef.current = true;
      window.setTimeout(() => {
        suppressNextClickRef.current = false;
      }, 0);
    }
    dragStateRef.current = null;
    setIsDragging(false);
  };

  const handleWheel = (e: ReactWheelEvent<SVGSVGElement>) => {
    if (!onWheelZoom || (!e.ctrlKey && !e.metaKey)) return;
    e.preventDefault();
    onWheelZoom(e.deltaY < 0 ? 0.15 : -0.15);
  };

  const cx = worldWidth / 2;
  const cy = worldHeight / 2;
  const worldTransform = `translate(${cx + pan.x} ${cy + pan.y}) scale(${zoom}) translate(${-cx} ${-cy})`;

  return (
    <section
      aria-label="Interactive dependency graph"
      className="border border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]"
    >
      {/* Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] bg-[#141512] px-4 py-3">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Live AST Topology · Drag to Pan · Click Node to Inspect
        </span>

        <div className="flex flex-wrap items-center gap-3 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#72947B]" /> Incoming
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#C65E3D]" /> Outgoing
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#8E8D85]" /> External
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#D95749]" /> Unresolved
          </span>
        </div>
      </div>

      {/* Scrollable / Pannable Graph Viewport */}
      <div className="obsidian-grid-bg overflow-hidden p-2 sm:p-4">
        <svg
          data-testid="dependency-graph-svg"
          viewBox={`0 0 ${worldWidth} ${worldHeight}`}
          preserveAspectRatio="xMidYMid meet"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          onPointerLeave={handlePointerUp}
          onWheel={handleWheel}
          className={`h-[400px] w-full select-none sm:h-[460px] ${
            isDragging ? 'cursor-grabbing' : 'cursor-grab'
          }`}
          role="img"
          aria-label="Interactive repository file dependency graph"
        >
          <defs>
            <marker
              id="dep-arrow-outgoing"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5.5"
              markerHeight="5.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#C65E3D" />
            </marker>
            <marker
              id="dep-arrow-incoming"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5.5"
              markerHeight="5.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#72947B" />
            </marker>
            <marker
              id="dep-arrow-muted"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#4A4B43" />
            </marker>
          </defs>

          <g data-testid="dependency-graph-world" transform={worldTransform}>
            {/* Directed Edges */}
            {edges.map((edge) => {
              const fromPos = positionMap.get(edge.source);
              const toPos = positionMap.get(edge.target);
              if (!fromPos || !toPos) return null;

              const isIncomingEdge = incomingEdgeIds.has(edge.id);
              const isOutgoingEdge = outgoingEdgeIds.has(edge.id);
              const isRelated = relatedEdgeIds.has(edge.id);

              const strokeColor = isIncomingEdge
                ? '#72947B'
                : isOutgoingEdge
                  ? '#C65E3D'
                  : '#4A4B43';
              const markerEnd = isIncomingEdge
                ? 'url(#dep-arrow-incoming)'
                : isOutgoingEdge
                  ? 'url(#dep-arrow-outgoing)'
                  : 'url(#dep-arrow-muted)';

              const isBidirectional = bidirectionalEdgeKeys.has(
                `${edge.source}->${edge.target}`,
              );
              const { path, labelX, labelY } = buildEdgePath(
                fromPos.x,
                fromPos.y,
                toPos.x,
                toPos.y,
                fromPos.width,
                fromPos.height,
                edge.source === edge.target,
                isBidirectional,
              );

              return (
                <g
                  key={edge.id}
                  data-testid={`dep-edge-${edge.id}`}
                  data-direction={
                    isIncomingEdge ? 'incoming' : isOutgoingEdge ? 'outgoing' : 'ambient'
                  }
                  opacity={isRelated ? 1 : 0.25}
                >
                  <path
                    d={path}
                    fill="none"
                    stroke={strokeColor}
                    strokeWidth={isRelated ? 2 : 1.15}
                    strokeDasharray={
                      edge.resolution_status === 'unresolved'
                        ? '5 4'
                        : edge.resolution_status === 'external'
                          ? '3 3'
                          : undefined
                    }
                    markerEnd={markerEnd}
                  />
                  {isRelated && (
                    <g>
                      <rect
                        x={labelX - 34}
                        y={labelY - 8.5}
                        width="68"
                        height="16"
                        rx="2"
                        fill="#141512"
                        stroke="#31322C"
                      />
                      <text
                        x={labelX}
                        y={labelY + 2.5}
                        textAnchor="middle"
                        fill="#D8D4C8"
                        fontSize="8"
                        fontFamily="IBM Plex Mono, monospace"
                      >
                        {edge.dependency_type}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}

            {/* Repository & Package Nodes */}
            {positionedNodes.map((item) => {
              const { node, x, y, width, height, isHub, inCycle } = item;
              const isSelected = node.id === selectedNodeId;
              const isIncoming = incomingIds.has(node.id);
              const isOutgoing = outgoingIds.has(node.id);
              const isRelated = allRelatedIds.has(node.id);
              const isSearchHit = hasSearchQuery && matchedSearchIds.has(node.id);

              const dimmed =
                (!isRelated && !isSearchHit) ||
                (hasSearchQuery && !isSearchHit && !isSelected);

              const accentColor = getNodeAccentColor(node);
              const highlightStroke = isSelected
                ? '#C65E3D'
                : isIncoming
                  ? '#72947B'
                  : isOutgoing
                    ? '#C65E3D'
                    : isHub
                      ? '#D99442'
                      : accentColor;

              const roleLabel = isSelected
                ? 'SELECTED'
                : isIncoming
                  ? 'INCOMING'
                  : isOutgoing
                    ? 'OUTGOING'
                    : inCycle
                      ? 'CYCLE'
                      : isHub
                        ? 'HUB'
                        : node.node_kind === 'external_package'
                          ? 'EXTERNAL'
                          : node.node_kind === 'unresolved_target'
                            ? 'UNRESOLVED'
                            : node.file_type.toUpperCase();

              const shortName =
                node.file_name.length > 20
                  ? `${node.file_name.slice(0, 18)}…`
                  : node.file_name;

              const left = x - width / 2;
              const top = y - height / 2;

              return (
                <g
                  key={node.id}
                  data-testid={`dep-node-${node.id}`}
                  data-selected={isSelected ? 'true' : 'false'}
                  data-relation={
                    isSelected
                      ? 'selected'
                      : isIncoming
                        ? 'incoming'
                        : isOutgoing
                          ? 'outgoing'
                          : 'other'
                  }
                  role="button"
                  tabIndex={0}
                  aria-label={`${node.file_name}, ${node.language}, ${node.dependency_count} dependencies`}
                  onClick={() => {
                    if (suppressNextClickRef.current) return;
                    onSelectNode(node.id);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      onSelectNode(node.id);
                    }
                  }}
                  opacity={dimmed ? 0.3 : 1}
                  className="cursor-pointer focus:outline-none"
                >
                  <title>{`${node.file_path} (${node.language}) · ${node.dependency_count} dependencies`}</title>

                  {(isSelected || isSearchHit || isHub) && (
                    <rect
                      x={left - 5}
                      y={top - 5}
                      width={width + 10}
                      height={height + 10}
                      rx="3"
                      fill="none"
                      stroke={
                        isSelected
                          ? '#C65E3D'
                          : isSearchHit
                            ? '#D99442'
                            : '#D99442'
                      }
                      strokeWidth={isSelected ? 1.6 : 1.1}
                      strokeDasharray={
                        !isSelected && (isSearchHit || isHub) ? '4 3' : undefined
                      }
                      opacity={isSelected || isSearchHit ? 1 : 0.6}
                    />
                  )}

                  <rect
                    x={left}
                    y={top}
                    width={width}
                    height={height}
                    rx="2"
                    fill={isSelected ? '#262722' : '#161714'}
                    stroke={highlightStroke}
                    strokeWidth={isSelected ? 2 : isHub ? 1.5 : 1.15}
                  />

                  <rect
                    x={left}
                    y={top}
                    width={width}
                    height="3"
                    fill={accentColor}
                  />

                  <text
                    x={left + 10}
                    y={top + 17}
                    fill={
                      isIncoming
                        ? '#72947B'
                        : isOutgoing || isSelected
                          ? '#E58A6A'
                          : inCycle
                            ? '#D95749'
                            : '#A8A69E'
                    }
                    fontSize="8"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {roleLabel}
                  </text>

                  <text
                    x={left + width - 10}
                    y={top + 17}
                    textAnchor="end"
                    fill={isHub ? '#D99442' : '#A8A69E'}
                    fontSize="8.5"
                    fontWeight={isHub ? '600' : '500'}
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {node.dependency_count} dep{node.dependency_count === 1 ? '' : 's'}
                  </text>

                  <text
                    x={left + 10}
                    y={top + 35}
                    fill="#F3F1E8"
                    fontSize="10.5"
                    fontWeight="500"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {shortName}
                  </text>

                  <text
                    x={left + 10}
                    y={top + 49}
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {node.language} · ↓{node.incoming_count} ↑{node.outgoing_count}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      {/* Canvas Footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#31322C] bg-[#141512] px-4 py-2.5 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
        <div className="flex flex-wrap items-center gap-3">
          <span>
            Highlighted: {allRelatedIds.size} connected node
            {allRelatedIds.size === 1 ? '' : 's'} ({incomingIds.size} incoming ·{' '}
            {outgoingIds.size} outgoing)
          </span>
          {circularCount > 0 && (
            <span className="border border-[#D95749]/45 bg-[#D95749]/15 px-1.5 py-0.5 text-[#F08A7E]">
              {circularCount} circular cycle{circularCount === 1 ? '' : 's'} detected
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {isViewCapped && onLoadMoreNodes && (
            <button
              type="button"
              onClick={onLoadMoreNodes}
              className="cursor-pointer border border-[#D99442]/55 bg-[#D99442]/12 px-2 py-0.5 text-[#E8B168] hover:border-[#C65E3D] hover:text-[#F3F1E8]"
            >
              Showing {positionedNodes.length}/{totalMatchingNodes} nodes · Show more
            </button>
          )}
          <span>Ctrl+Scroll to zoom</span>
        </div>
      </div>
    </section>
  );
}
