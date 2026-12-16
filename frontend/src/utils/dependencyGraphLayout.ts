import type { DependencyGraphEdge, DependencyGraphNode } from '../types/api';

export interface PositionedGraphNode {
  node: DependencyGraphNode;
  x: number;
  y: number;
  width: number;
  height: number;
  isHub: boolean;
  inCycle: boolean;
}

export interface ComputedGraphLayout {
  positionedNodes: PositionedGraphNode[];
  positionMap: Map<string, PositionedGraphNode>;
  bidirectionalEdgeKeys: Set<string>;
  worldWidth: number;
  worldHeight: number;
}

export interface ReachabilityResult {
  incomingIds: Set<string>;
  outgoingIds: Set<string>;
  allRelatedIds: Set<string>;
  incomingEdgeIds: Set<string>;
  outgoingEdgeIds: Set<string>;
  relatedEdgeIds: Set<string>;
}

const NODE_WIDTH = 164;
const NODE_HEIGHT = 60;
const COL_GAP = 236;
const ROW_GAP = 86;
const PAD_X = 115;
const PAD_Y = 72;

const LANGUAGE_COLORS: Record<string, string> = {
  Python: '#72947B',
  TypeScript: '#C65E3D',
  JavaScript: '#C6A95D',
  Java: '#D99442',
  Go: '#6B9AC4',
};

export function getNodeAccentColor(node: DependencyGraphNode): string {
  if (node.node_kind === 'unresolved_target') return '#D95749';
  if (node.node_kind === 'external_package') return '#8E8D85';
  return LANGUAGE_COLORS[node.language] ?? '#A8A69E';
}

export function getLanguageColor(language: string): string {
  return LANGUAGE_COLORS[language] ?? '#A8A69E';
}

export function computeHubThreshold(nodes: DependencyGraphNode[]): number {
  const internalDegrees = nodes
    .filter((n) => n.node_kind === 'internal_file' && n.dependency_count > 0)
    .map((n) => n.dependency_count)
    .sort((a, b) => b - a);
  if (internalDegrees.length < 3) {
    return Number.POSITIVE_INFINITY;
  }
  const topQuartileIdx = Math.max(0, Math.floor(internalDegrees.length * 0.2) - 1);
  return Math.max(3, internalDegrees[topQuartileIdx]);
}

export function computeCircularNodeIds(circularDependencies: string[][]): Set<string> {
  const ids = new Set<string>();
  for (const cycle of circularDependencies) {
    for (const filePath of cycle) {
      ids.add(`file:${filePath}`);
    }
  }
  return ids;
}

export function computeReachableGraph(
  startId: string,
  edges: DependencyGraphEdge[],
  depth: 1 | 2,
): ReachabilityResult {
  const incomingIds = new Set<string>();
  const outgoingIds = new Set<string>();
  const incomingEdgeIds = new Set<string>();
  const outgoingEdgeIds = new Set<string>();

  if (!startId) {
    return {
      incomingIds,
      outgoingIds,
      allRelatedIds: new Set<string>(),
      incomingEdgeIds,
      outgoingEdgeIds,
      relatedEdgeIds: new Set<string>(),
    };
  }

  // Forward BFS (dependencies) with visited set so cycles never loop
  let frontierOut = new Set<string>([startId]);
  const visitedOut = new Set<string>([startId]);
  for (let hop = 0; hop < depth; hop += 1) {
    const next = new Set<string>();
    for (const edge of edges) {
      if (frontierOut.has(edge.source)) {
        outgoingEdgeIds.add(edge.id);
        if (edge.target !== startId) {
          outgoingIds.add(edge.target);
        }
        if (!visitedOut.has(edge.target)) {
          visitedOut.add(edge.target);
          next.add(edge.target);
        }
      }
    }
    frontierOut = next;
    if (frontierOut.size === 0) break;
  }

  // Reverse BFS (incoming callers) with visited set so cycles never loop
  let frontierIn = new Set<string>([startId]);
  const visitedIn = new Set<string>([startId]);
  for (let hop = 0; hop < depth; hop += 1) {
    const next = new Set<string>();
    for (const edge of edges) {
      if (frontierIn.has(edge.target)) {
        incomingEdgeIds.add(edge.id);
        if (edge.source !== startId) {
          incomingIds.add(edge.source);
        }
        if (!visitedIn.has(edge.source)) {
          visitedIn.add(edge.source);
          next.add(edge.source);
        }
      }
    }
    frontierIn = next;
    if (frontierIn.size === 0) break;
  }

  const allRelatedIds = new Set<string>([startId, ...incomingIds, ...outgoingIds]);
  const relatedEdgeIds = new Set<string>([...incomingEdgeIds, ...outgoingEdgeIds]);

  return {
    incomingIds,
    outgoingIds,
    allRelatedIds,
    incomingEdgeIds,
    outgoingEdgeIds,
    relatedEdgeIds,
  };
}

export function selectBoundedVisibleSubgraph(
  nodes: DependencyGraphNode[],
  edges: DependencyGraphEdge[],
  selectedNodeId: string,
  matchedSearchIds: Set<string>,
  maxNodes: number,
): {
  visibleNodes: DependencyGraphNode[];
  visibleEdges: DependencyGraphEdge[];
  isViewCapped: boolean;
} {
  if (nodes.length <= maxNodes) {
    return {
      visibleNodes: nodes,
      visibleEdges: edges,
      isViewCapped: false,
    };
  }

  const priorityIds = new Set<string>();
  if (selectedNodeId) {
    priorityIds.add(selectedNodeId);
    for (const e of edges) {
      if (e.source === selectedNodeId) priorityIds.add(e.target);
      if (e.target === selectedNodeId) priorityIds.add(e.source);
    }
  }
  for (const id of matchedSearchIds) {
    priorityIds.add(id);
  }

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const selectedList: DependencyGraphNode[] = [];
  const added = new Set<string>();

  for (const id of priorityIds) {
    const node = nodeMap.get(id);
    if (node && !added.has(id)) {
      selectedList.push(node);
      added.add(id);
    }
    if (selectedList.length >= maxNodes) break;
  }

  if (selectedList.length < maxNodes) {
    for (const node of nodes) {
      if (added.has(node.id)) continue;
      selectedList.push(node);
      added.add(node.id);
      if (selectedList.length >= maxNodes) break;
    }
  }

  const keptIds = new Set(selectedList.map((n) => n.id));
  const visibleEdges = edges.filter(
    (e) => keptIds.has(e.source) && keptIds.has(e.target),
  );

  return {
    visibleNodes: selectedList,
    visibleEdges,
    isViewCapped: selectedList.length < nodes.length,
  };
}

export function computeLayeredGraphLayout(
  nodes: DependencyGraphNode[],
  edges: DependencyGraphEdge[],
  circularNodeIds: Set<string>,
  hubThreshold: number,
): ComputedGraphLayout {
  if (nodes.length === 0) {
    return {
      positionedNodes: [],
      positionMap: new Map(),
      bidirectionalEdgeKeys: new Set(),
      worldWidth: 840,
      worldHeight: 420,
    };
  }

  const internalNodes = nodes.filter((n) => n.node_kind === 'internal_file');
  const externalNodes = nodes.filter((n) => n.node_kind === 'external_package');
  const unresolvedNodes = nodes.filter((n) => n.node_kind === 'unresolved_target');

  // Compute acyclic longest-path topological rank across internal nodes safely
  const internalSet = new Set(internalNodes.map((n) => n.id));
  const internalAdj = new Map<string, string[]>();
  const inDeg = new Map<string, number>();
  for (const n of internalNodes) {
    internalAdj.set(n.id, []);
    inDeg.set(n.id, 0);
  }
  for (const e of edges) {
    if (internalSet.has(e.source) && internalSet.has(e.target) && e.source !== e.target) {
      internalAdj.get(e.source)?.push(e.target);
      inDeg.set(e.target, (inDeg.get(e.target) ?? 0) + 1);
    }
  }

  const rankMap = new Map<string, number>();
  const queue: string[] = [];
  for (const n of internalNodes) {
    if ((inDeg.get(n.id) ?? 0) === 0) {
      queue.push(n.id);
      rankMap.set(n.id, 0);
    }
  }

  const processed = new Set<string>();
  while (queue.length > 0) {
    const cur = queue.shift() as string;
    processed.add(cur);
    const curRank = rankMap.get(cur) ?? 0;
    for (const nxt of internalAdj.get(cur) ?? []) {
      const nextRank = Math.max(rankMap.get(nxt) ?? 0, curRank + 1);
      rankMap.set(nxt, Math.min(nextRank, 6));
      const rem = (inDeg.get(nxt) ?? 1) - 1;
      inDeg.set(nxt, rem);
      if (rem === 0) {
        queue.push(nxt);
      }
    }
  }

  // Assign remaining cycle members cleanly into balanced ranks
  for (const n of internalNodes) {
    if (!processed.has(n.id)) {
      const heuristicRank = n.outgoing_count > 0 && n.incoming_count === 0 ? 0 : 1;
      rankMap.set(n.id, heuristicRank);
    }
  }

  // Build ordered columns
  const columnBuckets = new Map<number, DependencyGraphNode[]>();
  let maxInternalRank = 0;
  for (const n of internalNodes) {
    const r = rankMap.get(n.id) ?? 0;
    if (r > maxInternalRank) maxInternalRank = r;
    const bucket = columnBuckets.get(r) ?? [];
    bucket.push(n);
    columnBuckets.set(r, bucket);
  }

  const columns: DependencyGraphNode[][] = [];
  const maxPerCol = 10;
  for (let r = 0; r <= maxInternalRank; r += 1) {
    const items = columnBuckets.get(r) ?? [];
    if (items.length === 0) continue;
    for (let i = 0; i < items.length; i += maxPerCol) {
      columns.push(items.slice(i, i + maxPerCol));
    }
  }

  if (externalNodes.length > 0) {
    for (let i = 0; i < externalNodes.length; i += maxPerCol) {
      columns.push(externalNodes.slice(i, i + maxPerCol));
    }
  }
  if (unresolvedNodes.length > 0) {
    for (let i = 0; i < unresolvedNodes.length; i += maxPerCol) {
      columns.push(unresolvedNodes.slice(i, i + maxPerCol));
    }
  }

  const maxRows = Math.max(1, ...columns.map((c) => c.length));
  const worldWidth = Math.max(840, PAD_X * 2 + Math.max(0, columns.length - 1) * COL_GAP);
  const worldHeight = Math.max(420, PAD_Y * 2 + Math.max(0, maxRows - 1) * ROW_GAP);

  const positionedNodes: PositionedGraphNode[] = [];
  const positionMap = new Map<string, PositionedGraphNode>();

  columns.forEach((colNodes, colIdx) => {
    const colSpan = Math.max(0, colNodes.length - 1) * ROW_GAP;
    const startY = (worldHeight - colSpan) / 2;
    const x =
      columns.length === 1
        ? worldWidth / 2
        : PAD_X + colIdx * COL_GAP;

    colNodes.forEach((node, rowIdx) => {
      const y = startY + rowIdx * ROW_GAP;
      const item: PositionedGraphNode = {
        node,
        x,
        y,
        width: NODE_WIDTH,
        height: NODE_HEIGHT,
        isHub: node.node_kind === 'internal_file' && node.dependency_count >= hubThreshold,
        inCycle: circularNodeIds.has(node.id),
      };
      positionedNodes.push(item);
      positionMap.set(node.id, item);
    });
  });

  // Track opposing directed pairs so A <-> B arrows curve apart instead of colliding
  const pairSet = new Set(edges.map((e) => `${e.source}->${e.target}`));
  const bidirectionalEdgeKeys = new Set<string>();
  for (const e of edges) {
    if (e.source !== e.target && pairSet.has(`${e.target}->${e.source}`)) {
      bidirectionalEdgeKeys.add(`${e.source}->${e.target}`);
    }
  }

  return {
    positionedNodes,
    positionMap,
    bidirectionalEdgeKeys,
    worldWidth,
    worldHeight,
  };
}
