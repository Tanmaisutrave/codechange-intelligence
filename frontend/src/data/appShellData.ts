export interface DemoRepository {
  id: string;
  name: string;
  owner: string;
  branch: string;
  lastCommit: string;
  lastCommitSummary: string;
  filesTracked: number;
  commitsIndexed: number;
  illustrativeRisk: 'High' | 'Medium' | 'Low';
  illustrativeScore: number;
  primaryLanguage: string;
  recentActivity: Array<{
    id: string;
    commit: string;
    message: string;
    author: string;
    timestamp: string;
    tier: 'High' | 'Medium' | 'Low';
  }>;
}

export interface DemoNotification {
  id: string;
  title: string;
  detail: string;
  timestamp: string;
  status: 'high' | 'warning' | 'info';
  unread: boolean;
}

export interface AppRouteMeta {
  path: string;
  title: string;
  breadcrumb: string;
  sectionIndex: string;
  sectionLabel: string;
  description: string;
}

export const DEMO_REPOSITORIES: DemoRepository[] = [
  {
    id: 'payment-service',
    name: 'payment-service',
    owner: 'acme-core',
    branch: 'main',
    lastCommit: '8f4a92c',
    lastCommitSummary: 'refactor(auth): tighten rotating token window & revocation check',
    filesTracked: 148,
    commitsIndexed: 2480,
    illustrativeRisk: 'High',
    illustrativeScore: 78,
    primaryLanguage: 'TypeScript',
    recentActivity: [
      {
        id: 'act-1',
        commit: '8f4a92c',
        message: 'refactor(auth): tighten rotating token window & revocation check',
        author: 'e.vasquez',
        timestamp: '18m ago',
        tier: 'High',
      },
      {
        id: 'act-2',
        commit: '3c19e0b',
        message: 'fix(codec): guard variable-length ISO8583 frame bounds',
        author: 'r.nadar',
        timestamp: '2h ago',
        tier: 'Medium',
      },
      {
        id: 'act-3',
        commit: '9a24d11',
        message: 'test(ledger): expand idempotency lock expiry assertions',
        author: 'm.kovacs',
        timestamp: '6h ago',
        tier: 'Low',
      },
    ],
  },
  {
    id: 'campus-platform',
    name: 'campus-platform',
    owner: 'acme-edu',
    branch: 'develop',
    lastCommit: '4c91b0a',
    lastCommitSummary: 'feat(enrollment): queue concurrent course waitlist reconciler',
    filesTracked: 214,
    commitsIndexed: 1890,
    illustrativeRisk: 'Medium',
    illustrativeScore: 54,
    primaryLanguage: 'TypeScript / Python',
    recentActivity: [
      {
        id: 'act-4',
        commit: '4c91b0a',
        message: 'feat(enrollment): queue concurrent course waitlist reconciler',
        author: 's.lin',
        timestamp: '42m ago',
        tier: 'Medium',
      },
      {
        id: 'act-5',
        commit: '7f02e88',
        message: 'fix(schedule): prevent overlapping room slot allocation',
        author: 'a.patel',
        timestamp: '5h ago',
        tier: 'Medium',
      },
      {
        id: 'act-6',
        commit: '1b60c3d',
        message: 'docs(api): annotate semester rollover webhooks',
        author: 's.lin',
        timestamp: '1d ago',
        tier: 'Low',
      },
    ],
  },
  {
    id: 'authentication-api',
    name: 'authentication-api',
    owner: 'acme-core',
    branch: 'main',
    lastCommit: '2d7e31f',
    lastCommitSummary: 'chore(jwks): cache key rotation metadata with jitter backoff',
    filesTracked: 86,
    commitsIndexed: 1340,
    illustrativeRisk: 'Low',
    illustrativeScore: 28,
    primaryLanguage: 'Go / TypeScript',
    recentActivity: [
      {
        id: 'act-7',
        commit: '2d7e31f',
        message: 'chore(jwks): cache key rotation metadata with jitter backoff',
        author: 'k.omar',
        timestamp: '1h ago',
        tier: 'Low',
      },
      {
        id: 'act-8',
        commit: '5e18a04',
        message: 'test(oauth): add PKCE verifier length regression specs',
        author: 'k.omar',
        timestamp: '9h ago',
        tier: 'Low',
      },
      {
        id: 'act-9',
        commit: '6d94f22',
        message: 'fix(session): normalize cookie SameSite policy header',
        author: 'e.vasquez',
        timestamp: '2d ago',
        tier: 'Medium',
      },
    ],
  },
];

export const DEMO_NOTIFICATIONS: DemoNotification[] = [
  {
    id: 'notif-1',
    title: 'Simulated High-Risk Signal · 8f4a92c',
    detail: 'payment-service/src/auth/token.ts flagged in demo snapshot (78/100).',
    timestamp: '18m ago',
    status: 'high',
    unread: true,
  },
  {
    id: 'notif-2',
    title: 'Complexity Delta Alert · verify.ts',
    detail: 'Illustrative branch path delta (+6) queued for review inspection.',
    timestamp: '2h ago',
    status: 'warning',
    unread: true,
  },
  {
    id: 'notif-3',
    title: 'Workspace Shell Ready',
    detail: 'Phase 3 application shell initialized with demo repository context.',
    timestamp: 'Today',
    status: 'info',
    unread: false,
  },
];

export const APP_ROUTE_META: Record<string, AppRouteMeta> = {
  '/app': {
    path: '/app',
    title: 'Overview',
    breadcrumb: 'Overview',
    sectionIndex: '00',
    sectionLabel: 'Workspace Overview',
    description:
      'High-level editorial summary of the selected repository workspace and quick entry points.',
  },
  '/app/repositories': {
    path: '/app/repositories',
    title: 'Repositories',
    breadcrumb: 'Repositories',
    sectionIndex: '01',
    sectionLabel: 'Repository Registry',
    description:
      'Connect GitHub repositories, inspect indexing status, and configure tracked branches.',
  },
  '/app/commits': {
    path: '/app/commits',
    title: 'Commit Intelligence',
    breadcrumb: 'Commit Intelligence',
    sectionIndex: '02',
    sectionLabel: 'Commit Analysis',
    description:
      'Inspect commit-level defect risk scores, churn vectors, and diff complexity deltas.',
  },
  '/app/files': {
    path: '/app/files',
    title: 'File Risk Explorer',
    breadcrumb: 'File Risk Explorer',
    sectionIndex: '03',
    sectionLabel: 'File-Level Risk',
    description:
      'Browse repository files ranked by historical defect density, volatility, and fan-out.',
  },
  '/app/dependencies': {
    path: '/app/dependencies',
    title: 'Dependency Graph',
    breadcrumb: 'Dependency Graph',
    sectionIndex: '04',
    sectionLabel: 'Blast Radius Topology',
    description:
      'Trace import relationships and downstream fault propagation across modified modules.',
  },
  '/app/model-insights': {
    path: '/app/model-insights',
    title: 'Model Insights',
    breadcrumb: 'Model Insights',
    sectionIndex: '05',
    sectionLabel: 'SHAP & Model Transparency',
    description:
      'Review global feature importance, SHAP attributions, and planned model calibration metrics.',
  },
  '/app/history': {
    path: '/app/history',
    title: 'Analysis History',
    breadcrumb: 'Analysis History',
    sectionIndex: '06',
    sectionLabel: 'Historical Audit Log',
    description:
      'Audit past commit evaluations, score trajectories, and exported engineering risk briefs.',
  },
  '/app/settings': {
    path: '/app/settings',
    title: 'Settings',
    breadcrumb: 'Settings',
    sectionIndex: '07',
    sectionLabel: 'Workspace Preferences',
    description:
      'Configure risk score thresholds, GitHub integration tokens, and notification rules.',
  },
};

export const OVERVIEW_QUICK_ACTIONS = [
  {
    to: '/app/repositories',
    index: '01',
    title: 'Analyze a repository',
    description: 'Inspect connected repositories, branch tracking, and upcoming GitHub sync.',
    tag: 'Repositories',
  },
  {
    to: '/app/commits',
    index: '02',
    title: 'Review commits',
    description: 'Prepare commit-level risk scoring views and diff complexity inspection.',
    tag: 'Commit Intelligence',
  },
  {
    to: '/app/files',
    index: '03',
    title: 'Explore file risks',
    description: 'Locate high-churn modules and ranked testing priorities across the codebase.',
    tag: 'File Risk Explorer',
  },
  {
    to: '/app/model-insights',
    index: '04',
    title: 'Inspect model insights',
    description: 'Examine planned SHAP feature attribution surfaces and evaluation telemetry.',
    tag: 'Model Insights',
  },
];
