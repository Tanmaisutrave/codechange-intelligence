export interface NavItem {
  label: string;
  href: string;
}

export interface DiffLine {
  lineNum: string;
  type: 'context' | 'add' | 'remove';
  content: string;
}

export interface ShapFeature {
  feature: string;
  value: string;
  impact: number; // positive increases risk, negative reduces risk
  label: string;
}

export interface DependencyNode {
  id: string;
  file: string;
  role: string;
  status: 'high-risk' | 'elevated' | 'nominal';
  x: number;
  y: number;
}

export interface DependencyEdge {
  from: string;
  to: string;
  highlighted?: boolean;
}

export interface IllustrativeCommit {
  id: string;
  shortHash: string;
  repo: string;
  branch: string;
  filePath: string;
  author: string;
  timestamp: string;
  locDelta: string;
  riskScore: number;
  riskTier: 'CRITICAL' | 'ELEVATED' | 'CONTROLLED';
  confidence: string;
  complexityDelta: string;
  recommendation: string;
  diff: DiffLine[];
  shap: ShapFeature[];
  nodes: DependencyNode[];
  edges: DependencyEdge[];
}

export interface StepItem {
  number: string;
  title: string;
  description: string;
  annotation: string;
  metricLabel: string;
}

export interface MethodologyPillar {
  code: string;
  title: string;
  subtitle: string;
  description: string;
  signals: string[];
}

export const NAV_ITEMS: NavItem[] = [
  { label: 'Product', href: '#product' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'Features', href: '#features' },
  { label: 'Methodology', href: '#methodology' },
  { label: 'About', href: '#about' },
];

export const ILLUSTRATIVE_COMMITS: IllustrativeCommit[] = [
  {
    id: 'commit-retry',
    shortHash: '8f4a92c',
    repo: 'acme-core / payments-engine',
    branch: 'feat/idempotency-retry',
    filePath: 'src/settlement/RetryPolicy.ts',
    author: 'm.kovacs',
    timestamp: '14m ago · Illustrative',
    locDelta: '+142 / -38 LOC',
    riskScore: 84,
    riskTier: 'CRITICAL',
    confidence: '0.91 CI',
    complexityDelta: 'CC +7 (12 → 19)',
    recommendation: 'Prioritize integration tests on RetryPolicy.ts & LedgerClient.ts concurrency guard.',
    diff: [
      { lineNum: '104', type: 'context', content: 'export async function dispatchWithBackoff(tx: LedgerTx) {' },
      { lineNum: '105', type: 'remove', content: '  const windowMs = Math.min(BASE_MS * attempt, MAX_MS);' },
      { lineNum: '106', type: 'add', content: '  const jitter = tx.idempotencyKey ? 0 : cryptoBias();' },
      { lineNum: '107', type: 'add', content: '  if (!lockRegistry.acquire(tx.shardId, windowMs + jitter)) {' },
      { lineNum: '108', type: 'add', content: '    return queueFallback.requeue(tx, { bypassDedup: true });' },
      { lineNum: '109', type: 'context', content: '  }' },
    ],
    shap: [
      { feature: 'file_churn_30d', value: '19 edits', impact: 0.29, label: 'High 30-day churn' },
      { feature: 'coupling_fan_out', value: '8 modules', impact: 0.21, label: 'Dependency blast radius' },
      { feature: 'cyclomatic_delta', value: '+7 branches', impact: 0.18, label: 'Branching spike' },
      { feature: 'author_familiarity', value: '82% history', impact: -0.09, label: 'Prior module ownership' },
    ],
    nodes: [
      { id: 'retry', file: 'RetryPolicy.ts', role: 'Changed Target', status: 'high-risk', x: 52, y: 26 },
      { id: 'ledger', file: 'LedgerClient.ts', role: 'Downstream Caller', status: 'elevated', x: 162, y: 20 },
      { id: 'queue', file: 'QueueWorker.ts', role: 'Shared State', status: 'high-risk', x: 158, y: 78 },
      { id: 'webhook', file: 'WebhookSigner.ts', role: 'Leaf Consumer', status: 'nominal', x: 256, y: 50 },
    ],
    edges: [
      { from: 'retry', to: 'ledger', highlighted: true },
      { from: 'retry', to: 'queue', highlighted: true },
      { from: 'ledger', to: 'webhook', highlighted: false },
      { from: 'queue', to: 'webhook', highlighted: true },
    ],
  },
  {
    id: 'commit-parser',
    shortHash: '3c19e0b',
    repo: 'acme-core / payments-engine',
    branch: 'fix/iso8583-bounds',
    filePath: 'src/codec/FieldFrameDecoder.ts',
    author: 'r.nadar',
    timestamp: '2h ago · Illustrative',
    locDelta: '+48 / -19 LOC',
    riskScore: 58,
    riskTier: 'ELEVATED',
    confidence: '0.86 CI',
    complexityDelta: 'CC +3 (8 → 11)',
    recommendation: 'Add boundary fuzz cases for variable-length header slices in FieldFrameDecoder.ts.',
    diff: [
      { lineNum: '41', type: 'context', content: 'function parseLengthHeader(buf: Uint8Array, offset: number) {' },
      { lineNum: '42', type: 'remove', content: '  if (offset + 2 > buf.length) throw new FrameError();' },
      { lineNum: '43', type: 'add', content: '  if (offset + 4 > buf.byteLength) return FrameSlice.EOF;' },
      { lineNum: '44', type: 'add', content: '  const header = view.getUint32(offset, false);' },
      { lineNum: '45', type: 'context', content: '  return decodeVariablePayload(buf, header);' },
      { lineNum: '46', type: 'context', content: '}' },
    ],
    shap: [
      { feature: 'boundary_ast_depth', value: 'depth 5', impact: 0.22, label: 'Pointer offset shift' },
      { feature: 'historical_bug_density', value: '4 prior fixes', impact: 0.17, label: 'Prior defect cluster' },
      { feature: 'test_touch_ratio', value: '0.68 cov', impact: -0.11, label: 'Paired spec update' },
      { feature: 'coupling_fan_out', value: '3 modules', impact: 0.06, label: 'Contained fan-out' },
    ],
    nodes: [
      { id: 'decoder', file: 'FieldFrameDecoder.ts', role: 'Changed Target', status: 'elevated', x: 56, y: 48 },
      { id: 'router', file: 'IsoRouter.ts', role: 'Upstream Parser', status: 'nominal', x: 162, y: 22 },
      { id: 'audit', file: 'PayloadAudit.ts', role: 'Sink Logger', status: 'nominal', x: 168, y: 76 },
      { id: 'spec', file: 'Decoder.spec.ts', role: 'Test Coverage', status: 'nominal', x: 256, y: 48 },
    ],
    edges: [
      { from: 'decoder', to: 'router', highlighted: true },
      { from: 'decoder', to: 'audit', highlighted: false },
      { from: 'router', to: 'spec', highlighted: false },
    ],
  },
];

export const THREE_STEPS: StepItem[] = [
  {
    number: '01',
    title: 'CONNECT',
    description: 'Connect your GitHub repository and access its development history.',
    annotation: 'GIT GRAPH & DIFF INGESTION',
    metricLabel: 'Commits · Authors · AST Deltas',
  },
  {
    number: '02',
    title: 'ANALYZE',
    description:
      'Our machine learning engine studies code changes, historical patterns, and software metrics.',
    annotation: 'TEMPORAL & STRUCTURAL SCORING',
    metricLabel: 'Complexity · Churn · Coupling',
  },
  {
    number: '03',
    title: 'UNDERSTAND',
    description:
      'Explore risk predictions, understand contributing factors, and discover testing recommendations.',
    annotation: 'SHAP EXPLAINABILITY & BLAST RADIUS',
    metricLabel: 'Feature Attributions · Test Focus',
  },
];

export const METHODOLOGY_PILLARS: MethodologyPillar[] = [
  {
    code: 'M-01',
    title: 'Explainable SHAP Attributions',
    subtitle: 'Transparent factor breakdown for every score',
    description:
      'Every prediction decomposes into auditable feature contributions—showing reviewers whether risk stems from rapid churn, branching complexity, or cross-module coupling.',
    signals: ['TreeSHAP Local Explanations', 'Historical Bug Co-Occurrence', 'Author Familiarity Weighting'],
  },
  {
    code: 'M-02',
    title: 'Dependency Blast Radius',
    subtitle: 'Graph-aware fault propagation mapping',
    description:
      'Static import graphs and co-change history reveal which downstream modules inherit risk when a central utility or state coordinator changes.',
    signals: ['Directed Import Topology', 'Co-Change Entropy', 'Critical Path Highlighting'],
  },
  {
    code: 'M-03',
    title: 'Actionable Review Briefs',
    subtitle: 'Targeted testing before merge',
    description:
      'Instead of noisy lint dumps, technical leads receive ranked file priorities and focused verification prompts calibrated to the diff.',
    signals: ['Ranked File Triage', 'Complexity Delta Audits', 'Regression Test Prompts'],
  },
];

export const SIGNAL_COMPARISON = [
  {
    signal: 'Cyclomatic Complexity Delta',
    surfaceView: '+18 net lines',
    forensicSignal: '+7 nested decision paths in critical lock path',
    weight: '+0.18 SHAP',
    severity: 'high' as const,
  },
  {
    signal: '30-Day Historical Churn',
    surfaceView: '1 modified file',
    forensicSignal: '19 edits across 4 prior hotfix commits',
    weight: '+0.29 SHAP',
    severity: 'high' as const,
  },
  {
    signal: 'Structural Fan-Out',
    surfaceView: '2 local imports',
    forensicSignal: '8 downstream payment & queue consumers',
    weight: '+0.21 SHAP',
    severity: 'warning' as const,
  },
  {
    signal: 'Module Ownership Continuity',
    surfaceView: '1 reviewer assigned',
    forensicSignal: 'Author wrote 82% of historical baseline',
    weight: '-0.09 SHAP',
    severity: 'safe' as const,
  },
];

export const FOOTER_COLUMNS = [
  {
    heading: 'Product',
    links: [
      { label: 'Overview', href: '#product' },
      { label: 'How It Works', href: '#how-it-works' },
      { label: 'Risk Preview', href: '#hero-preview' },
    ],
  },
  {
    heading: 'Platform',
    links: [
      { label: 'Features', href: '#features' },
      { label: 'Methodology', href: '#methodology' },
      { label: 'SHAP Transparency', href: '#methodology' },
    ],
  },
  {
    heading: 'Connect',
    links: [
      { label: 'GitHub', href: 'https://github.com', external: true },
      { label: 'About', href: '#about' },
      { label: 'Contact', href: 'mailto:hello@codechange.dev', external: true },
    ],
  },
];
