import type { ShapFeature } from './landingData';

export interface ShowcaseFileItem {
  path: string;
  riskScore: number;
  riskLevel: 'High' | 'Medium' | 'Low';
  churn30d: string;
  complexityDelta: string;
  annotation: string;
  linesChanged: string;
  topDrivers: ShapFeature[];
}

export interface ProductShowcaseData {
  repository: string;
  branch: string;
  latestCommit: string;
  filesChanged: number;
  riskScore: number;
  overallRisk: 'High' | 'Medium' | 'Low';
  riskCategory: string;
  suggestedAction: string;
  commitMessage: string;
  author: string;
  committedAt: string;
  annotations: Array<{
    code: string;
    label: string;
    detail: string;
    severity: 'danger' | 'warning' | 'accent';
  }>;
  riskDistribution: Array<{
    tier: 'High' | 'Medium' | 'Low';
    count: number;
    percent: number;
    color: string;
  }>;
  files: ShowcaseFileItem[];
}

export interface WorkflowStepData {
  number: string;
  title: string;
  description: string;
  eyebrow: string;
  visualType: 'connect' | 'extract' | 'predict' | 'understand';
}

export interface FeatureItemData {
  number: string;
  title: string;
  summary: string;
  detail: string;
  surface: 'dark' | 'ivory' | 'ivory-deep';
  visualId:
    | 'commit-risk'
    | 'file-risk'
    | 'bug-patterns'
    | 'dependency-graph'
    | 'shap-ai'
    | 'testing-insights';
}

export interface MethodologyPillarItem {
  number: string;
  title: string;
  summary: string;
  items: string[];
}

export interface PipelineStage {
  id: string;
  step: string;
  label: string;
  sublabel: string;
  inputs: string;
  outputs: string;
  note: string;
}

export interface RiskTierData {
  id: 'low' | 'medium' | 'high';
  label: string;
  range: string;
  min: number;
  max: number;
  color: string;
  summary: string;
  guidance: string;
}

export const PRODUCT_SHOWCASE_DATA: ProductShowcaseData = {
  repository: 'payment-service',
  branch: 'main',
  latestCommit: '8f4a92c',
  filesChanged: 12,
  riskScore: 78,
  overallRisk: 'High',
  riskCategory: 'Authentication',
  suggestedAction: 'Additional testing recommended',
  commitMessage: 'refactor(auth): tighten rotating token window & session revocation check',
  author: 'e.vasquez',
  committedAt: 'Simulated snapshot · Illustrative ML preview',
  annotations: [
    {
      code: 'SIG-01',
      label: 'Historical bug pattern detected',
      detail: '3 prior hotfix commits touched token expiry boundary checks in the last 45 days.',
      severity: 'danger',
    },
    {
      code: 'SIG-02',
      label: 'High-complexity code path',
      detail: 'Nested conditional branching increased in verify.ts (+6 cyclomatic paths).',
      severity: 'warning',
    },
    {
      code: 'SIG-03',
      label: 'Dependency impact detected',
      detail: 'Token verification fans out across 5 downstream billing & session consumers.',
      severity: 'accent',
    },
  ],
  riskDistribution: [
    { tier: 'High', count: 3, percent: 25, color: '#D95749' },
    { tier: 'Medium', count: 4, percent: 33, color: '#D99442' },
    { tier: 'Low', count: 5, percent: 42, color: '#72947B' },
  ],
  files: [
    {
      path: 'src/auth/token.ts',
      riskScore: 86,
      riskLevel: 'High',
      churn30d: '14 commits / 30d',
      complexityDelta: 'CC +5 (11 → 16)',
      linesChanged: '+64 / -22',
      annotation: 'Historical bug pattern + clock-skew edge branch',
      topDrivers: [
        { feature: 'historical_bug_density', value: '3 hotfixes', impact: 0.31, label: 'Prior hotfix cluster' },
        { feature: 'cyclomatic_delta', value: '+5 paths', impact: 0.22, label: 'Branching increase' },
        { feature: 'coupling_fan_out', value: '5 callers', impact: 0.16, label: 'Shared auth primitive' },
        { feature: 'paired_unit_tests', value: 'auth.test.ts', impact: -0.08, label: 'Test file updated' },
      ],
    },
    {
      path: 'src/middleware/verify.ts',
      riskScore: 79,
      riskLevel: 'High',
      churn30d: '9 commits / 30d',
      complexityDelta: 'CC +6 (9 → 15)',
      linesChanged: '+49 / -18',
      annotation: 'High-complexity request guard path',
      topDrivers: [
        { feature: 'cyclomatic_delta', value: '+6 paths', impact: 0.28, label: 'Guard branch growth' },
        { feature: 'dependency_fan_in', value: '11 routes', impact: 0.24, label: 'API surface exposure' },
        { feature: 'churn_velocity_14d', value: '6 edits', impact: 0.14, label: 'Recent churn' },
        { feature: 'author_familiarity', value: '79% history', impact: -0.07, label: 'Familiar maintainer' },
      ],
    },
    {
      path: 'src/services/session.ts',
      riskScore: 54,
      riskLevel: 'Medium',
      churn30d: '6 commits / 30d',
      complexityDelta: 'CC +2 (8 → 10)',
      linesChanged: '+28 / -11',
      annotation: 'Downstream revocation cache sync',
      topDrivers: [
        { feature: 'shared_state_mutation', value: 'Redis store', impact: 0.19, label: 'Cache invalidation' },
        { feature: 'coupling_fan_out', value: '3 modules', impact: 0.12, label: 'Moderate fan-out' },
        { feature: 'historical_bug_density', value: '1 prior fix', impact: 0.08, label: 'Low bug history' },
        { feature: 'author_familiarity', value: '88% history', impact: -0.11, label: 'Primary owner' },
      ],
    },
    {
      path: 'tests/auth.test.ts',
      riskScore: 21,
      riskLevel: 'Low',
      churn30d: '5 commits / 30d',
      complexityDelta: 'CC +1 (4 → 5)',
      linesChanged: '+72 / -6',
      annotation: 'Verification coverage expansion',
      topDrivers: [
        { feature: 'test_assertion_ratio', value: '+14 cases', impact: -0.22, label: 'Coverage expansion' },
        { feature: 'production_coupling', value: '0 callers', impact: -0.12, label: 'Isolated test suite' },
        { feature: 'diff_size_lines', value: '78 lines', impact: 0.06, label: 'Moderate diff size' },
        { feature: 'mock_boundary_count', value: '2 stubs', impact: 0.04, label: 'Clock stubbing' },
      ],
    },
  ],
};

export const WORKFLOW_STEPS: WorkflowStepData[] = [
  {
    number: '01',
    title: 'CONNECT YOUR REPOSITORY',
    description:
      'Connect a GitHub repository and access the history behind your software changes.',
    eyebrow: 'REPOSITORY INGESTION',
    visualType: 'connect',
  },
  {
    number: '02',
    title: 'EXTRACT CHANGE SIGNALS',
    description:
      'Examine code churn, file complexity, historical bug fixes, and dependency relationships.',
    eyebrow: 'METRIC & GRAPH EXTRACTION',
    visualType: 'extract',
  },
  {
    number: '03',
    title: 'PREDICT DEFECT RISK',
    description:
      'Machine learning models identify changes that exhibit patterns associated with historical software defects.',
    eyebrow: 'PROBABILISTIC SCORING',
    visualType: 'predict',
  },
  {
    number: '04',
    title: 'UNDERSTAND THE RESULT',
    description:
      'Explore contributing factors, inspect vulnerable files, and prioritize additional testing.',
    eyebrow: 'EXPLAINABLE BRIEFING',
    visualType: 'understand',
  },
];

export const FEATURE_ITEMS: FeatureItemData[] = [
  {
    number: '01',
    title: 'COMMIT RISK PREDICTION',
    summary: 'Analyze commits and predict their potential defect risk.',
    detail:
      'Scores every incoming commit across Low, Medium, and High thresholds before review cycles begin.',
    surface: 'dark',
    visualId: 'commit-risk',
  },
  {
    number: '02',
    title: 'FILE-LEVEL RISK DETECTION',
    summary: 'Identify files that may require additional testing.',
    detail:
      'Isolates which modified modules carry concentrated complexity or churn inside multi-file pull requests.',
    surface: 'ivory',
    visualId: 'file-risk',
  },
  {
    number: '03',
    title: 'HISTORICAL BUG PATTERN ANALYSIS',
    summary: 'Learn from historical bug-fixing commits and identify recurring patterns.',
    detail:
      'Correlates commit history against past defect-fixing patches to flag fragile subsystems.',
    surface: 'ivory-deep',
    visualId: 'bug-patterns',
  },
  {
    number: '04',
    title: 'DEPENDENCY IMPACT ANALYSIS',
    summary: 'Explore connections between modified files and dependent modules.',
    detail:
      'Inspect downstream callers and shared state consumers exposed to a modified interface.',
    surface: 'dark',
    visualId: 'dependency-graph',
  },
  {
    number: '05',
    title: 'EXPLAINABLE AI WITH SHAP',
    summary: 'Understand why a prediction was generated.',
    detail:
      'Decomposes each risk estimate into positive risk drivers and stabilizing factors with transparent weights.',
    surface: 'ivory',
    visualId: 'shap-ai',
  },
  {
    number: '06',
    title: 'ACTIONABLE TESTING INSIGHTS',
    summary: 'Generate testing recommendations based on the predicted risk.',
    detail:
      'Converts abstract risk scores into prioritized verification checklists ordered by defect exposure.',
    surface: 'ivory-deep',
    visualId: 'testing-insights',
  },
];

export const METHODOLOGY_PILLARS_P2: MethodologyPillarItem[] = [
  {
    number: '01',
    title: 'CHANGE METRICS',
    summary: 'Structural and volume signals captured directly from commit diffs.',
    items: [
      'Lines added and deleted',
      'Number of modified files',
      'Code churn',
      'Change size',
      'File modification history',
    ],
  },
  {
    number: '02',
    title: 'HISTORICAL DEFECT SIGNALS',
    summary: 'Temporal instability clues mined across repository commit logs.',
    items: [
      'Previous bug-fixing commits',
      'Defect-prone files',
      'Historical change frequency',
      'Recurring bug patterns',
    ],
  },
  {
    number: '03',
    title: 'MACHINE LEARNING',
    summary: 'Planned ensemble classification architecture for commit-level triage.',
    items: [
      'Random Forest',
      'XGBoost',
      'Feature engineering',
      'Classification',
      'Model evaluation',
    ],
  },
  {
    number: '04',
    title: 'EXPLAINABLE PREDICTIONS',
    summary: 'Local attribution layer built for human review transparency.',
    items: [
      'SHAP values',
      'Feature importance',
      'Local prediction explanations',
      'File-level risk interpretation',
    ],
  },
];

export const ML_PIPELINE_STAGES: PipelineStage[] = [
  {
    id: 'git-repo',
    step: '01',
    label: 'Git Repository',
    sublabel: 'Commit log & file tree',
    inputs: 'Branch snapshots, parent SHAs, author timestamps',
    outputs: 'Ordered commit DAG',
    note: 'Planned ingestion connector for GitHub repository history.',
  },
  {
    id: 'commit-extraction',
    step: '02',
    label: 'Commit Extraction',
    sublabel: 'Diffs & bug-fix tagging',
    inputs: 'Raw patches & commit messages',
    outputs: 'Modified hunks, churn counts, historical fix labels',
    note: 'Parses file-level additions, deletions, and co-change links.',
  },
  {
    id: 'feature-engineering',
    step: '03',
    label: 'Feature Engineering',
    sublabel: 'Complexity & coupling vectors',
    inputs: 'AST complexity deltas, 30d churn, import graph',
    outputs: 'Normalized commit & file feature matrix',
    note: 'Combines process metrics with structural dependency signals.',
  },
  {
    id: 'ml-prediction',
    step: '04',
    label: 'ML Prediction',
    sublabel: 'Random Forest / XGBoost',
    inputs: 'Engineered feature vectors',
    outputs: 'Defect risk probability (0–100)',
    note: 'Planned classification stage (models are not yet trained or operational).',
  },
  {
    id: 'shap-explanation',
    step: '05',
    label: 'SHAP Explanation',
    sublabel: 'Local feature attribution',
    inputs: 'Tree ensemble paths & baseline expectation',
    outputs: 'Per-feature positive & negative contributions',
    note: 'Explains why an individual commit scored Low, Medium, or High.',
  },
  {
    id: 'risk-report',
    step: '06',
    label: 'Risk Report',
    sublabel: 'File triage & test prompts',
    inputs: 'Risk tier, hotspots & SHAP attributions',
    outputs: 'Actionable engineering review brief',
    note: 'Surfaces prioritized files and targeted verification guidance.',
  },
];

export const RISK_TIERS: RiskTierData[] = [
  {
    id: 'low',
    label: 'LOW RISK',
    range: '0–39',
    min: 0,
    max: 39,
    color: '#72947B',
    summary: 'Routine or well-isolated changes with low historical defect correlation.',
    guidance: 'Standard peer review and automated CI checks are typically sufficient.',
  },
  {
    id: 'medium',
    label: 'MEDIUM RISK',
    range: '40–69',
    min: 40,
    max: 69,
    color: '#D99442',
    summary: 'Moderate complexity growth, cross-file edits, or elevated recent module churn.',
    guidance: 'Inspect highlighted files closely and verify edge-case unit test coverage.',
  },
  {
    id: 'high',
    label: 'HIGH RISK',
    range: '70–100',
    min: 70,
    max: 100,
    color: '#D95749',
    summary: 'Strong similarity to historical defect patterns, high fan-out, or steep complexity spikes.',
    guidance: 'Prioritize targeted integration testing and deeper review on flagged files.',
  },
];

export const SAMPLE_RISK_REPORT = {
  commit: '8f4a92c',
  riskScore: 78,
  classification: 'High',
  filesAnalyzed: 12,
  recommendedAction: 'Additional authentication testing.',
  disclaimer:
    'The score represents an illustrative risk estimate, not a guarantee that a defect exists.',
};

export const ABOUT_PILLARS = [
  {
    index: 'A-01',
    title: 'Our Mission',
    description:
      'Surface latent software risk early in the review cycle so engineering teams can focus testing effort where complexity and history converge.',
  },
  {
    index: 'A-02',
    title: 'Why Change-Risk Prediction Matters',
    description:
      'Review time is finite. Treating every diff as equally risky wastes verification cycles on trivial edits while subtle regressions slip past.',
  },
  {
    index: 'A-03',
    title: 'Explainability & Transparency',
    description:
      'An opaque score cannot earn developer trust. Every estimate is designed to pair with inspectable SHAP attributions and concrete file evidence.',
  },
  {
    index: 'A-04',
    title: 'Developer-Focused Decision Support',
    description:
      'Built to assist engineers, code reviewers, and technical leads—never to replace engineering judgment or automate blame.',
  },
];

export const FEATURE_TIMELINE_COMMITS = [
  { hash: '1a9c40d', label: 'feat(ledger): batch retry queue', bugFix: false, churn: 24 },
  { hash: '4d72e11', label: 'fix(auth): token window race', bugFix: true, churn: 68 },
  { hash: '7b03a8f', label: 'chore(codec): normalize headers', bugFix: false, churn: 19 },
  { hash: '9e51c30', label: 'fix(auth): clock skew expiry guard', bugFix: true, churn: 82 },
  { hash: '2c88f14', label: 'fix(verify): session null fallback', bugFix: true, churn: 74 },
  { hash: '8f4a92c', label: 'refactor(auth): rotating token check', bugFix: false, churn: 78, current: true },
];

export const FEATURE_GRAPH_NODES = [
  { id: 'token', label: 'token.ts', role: 'Modified Core', risk: 'high' as const, x: 58, y: 60 },
  { id: 'verify', label: 'verify.ts', role: 'Auth Middleware', risk: 'high' as const, x: 162, y: 28 },
  { id: 'session', label: 'session.ts', role: 'Session Store', risk: 'medium' as const, x: 162, y: 96 },
  { id: 'billing', label: 'billing.ts', role: 'Downstream API', risk: 'medium' as const, x: 266, y: 34 },
  { id: 'webhook', label: 'webhook.ts', role: 'Event Signer', risk: 'low' as const, x: 266, y: 92 },
];

export const FEATURE_GRAPH_EDGES = [
  { from: 'token', to: 'verify', critical: true },
  { from: 'token', to: 'session', critical: true },
  { from: 'verify', to: 'billing', critical: true },
  { from: 'session', to: 'webhook', critical: false },
  { from: 'verify', to: 'webhook', critical: false },
];

export const FOOTER_NAV_LINKS = [
  { label: 'Product', href: '#product' },
  { label: 'Features', href: '#features' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'Methodology', href: '#methodology' },
  { label: 'About', href: '#about' },
];
