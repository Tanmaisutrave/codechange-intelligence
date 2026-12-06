import type { RiskTier } from './dashboardData';

export type FileCategory =
  | 'Service'
  | 'Auth'
  | 'Database'
  | 'Controller'
  | 'Utility'
  | 'Test';

export interface FileRiskFactor {
  label: string;
  impact: number;
  detail: string;
}

export interface FileRiskRecord {
  id: string;
  repoId: string;
  filePath: string;
  fileName: string;
  fileType: FileCategory;
  riskScore: number;
  riskTier: RiskTier;
  churn30d: number;
  recentCommitCount: number;
  lastModified: string;
  requiresTesting: boolean;
  changeTrend: number[];
  riskFactors: FileRiskFactor[];
  relatedCommits: Array<{
    hash: string;
    message: string;
    date: string;
    riskTier: RiskTier;
  }>;
  explanation: string;
  recommendedTests: string[];
}

export const DEMO_FILE_RISKS: FileRiskRecord[] = [
  {
    id: 'f-payment-service',
    repoId: 'payment-service',
    filePath: 'src/payments/PaymentService.ts',
    fileName: 'PaymentService.ts',
    fileType: 'Service',
    riskScore: 88,
    riskTier: 'Critical',
    churn30d: 19,
    recentCommitCount: 8,
    lastModified: '2h ago',
    requiresTesting: true,
    changeTrend: [58, 64, 71, 76, 82, 88],
    riskFactors: [
      { label: '30-Day Churn Velocity', impact: 0.34, detail: '19 edits across 3 release cycles' },
      { label: 'Downstream Coupling', impact: 0.27, detail: 'Called by 9 checkout & ledger consumers' },
      { label: 'Cyclomatic Complexity', impact: 0.21, detail: 'CC 19 (+7 branches in retry guard)' },
    ],
    relatedCommits: [
      { hash: '8f4a92c', message: 'refactor: update payment processing flow', date: '18m ago', riskTier: 'High' },
      { hash: '6b12d9e', message: 'fix: handle expired authentication tokens', date: '2h ago', riskTier: 'Critical' },
    ],
    explanation:
      'High cumulative churn paired with branching retry logic places PaymentService.ts in the Critical band in this illustrative dataset.',
    recommendedTests: [
      'Add concurrency race tests for lockRegistry.acquire()',
      'Assert fallback queue deduplication flags under shard timeout',
    ],
  },
  {
    id: 'f-token-validator',
    repoId: 'payment-service',
    filePath: 'src/auth/TokenValidator.ts',
    fileName: 'TokenValidator.ts',
    fileType: 'Auth',
    riskScore: 82,
    riskTier: 'Critical',
    churn30d: 14,
    recentCommitCount: 6,
    lastModified: '18m ago',
    requiresTesting: true,
    changeTrend: [49, 55, 68, 74, 79, 82],
    riskFactors: [
      { label: 'Historical Bug Density', impact: 0.31, detail: '3 prior hotfixes in expiry checks' },
      { label: 'API Surface Fan-In', impact: 0.24, detail: '11 protected endpoints depend on validator' },
      { label: 'Boundary Logic Shifts', impact: 0.19, detail: 'Clock-skew drift calculation modified' },
    ],
    relatedCommits: [
      { hash: '6b12d9e', message: 'fix: handle expired authentication tokens', date: '2h ago', riskTier: 'Critical' },
      { hash: '8f4a92c', message: 'refactor: update payment processing flow', date: '18m ago', riskTier: 'High' },
    ],
    explanation:
      'Repeated modifications to token expiration and revocation windows correlate strongly with prior defect clusters.',
    recommendedTests: [
      'Verify positive and negative clock-skew drift boundaries',
      'Test revocation store outage fallback path',
    ],
  },
  {
    id: 'f-connection-pool',
    repoId: 'payment-service',
    filePath: 'src/database/ConnectionPool.ts',
    fileName: 'ConnectionPool.ts',
    fileType: 'Database',
    riskScore: 74,
    riskTier: 'High',
    churn30d: 11,
    recentCommitCount: 5,
    lastModified: '1d ago',
    requiresTesting: true,
    changeTrend: [44, 52, 60, 67, 71, 74],
    riskFactors: [
      { label: 'Resource Lifecycle Sensitivity', impact: 0.28, detail: 'Acquire/evict timeout thresholds adjusted' },
      { label: 'System-Wide Fan-In', impact: 0.22, detail: 'Shared persistence pool across workers' },
      { label: 'Recent Churn', impact: 0.14, detail: '11 edits over 30 days' },
    ],
    relatedCommits: [
      { hash: '3c19e0b', message: 'perf: optimize database query execution', date: 'Today, 09:30', riskTier: 'High' },
    ],
    explanation:
      'Changes to replica selection and connection timeout thresholds affect every database-backed worker.',
    recommendedTests: [
      'Run pool exhaustion soak test with aborted transactions',
      'Verify replica failover back to primary pool',
    ],
  },
  {
    id: 'f-checkout-controller',
    repoId: 'payment-service',
    filePath: 'src/api/CheckoutController.ts',
    fileName: 'CheckoutController.ts',
    fileType: 'Controller',
    riskScore: 68,
    riskTier: 'Medium',
    churn30d: 9,
    recentCommitCount: 4,
    lastModified: '2d ago',
    requiresTesting: true,
    changeTrend: [41, 45, 52, 58, 63, 68],
    riskFactors: [
      { label: 'Response Contract Shift', impact: 0.21, detail: 'Added HTTP 202 deferred status branch' },
      { label: 'Coupling to PaymentService', impact: 0.17, detail: 'Propagates settlement queue states' },
      { label: 'Test Parity', impact: -0.08, detail: 'Integration spec updated in prior PR' },
    ],
    relatedCommits: [
      { hash: '8f4a92c', message: 'refactor: update payment processing flow', date: '18m ago', riskTier: 'High' },
    ],
    explanation:
      'Moderate score driven by new HTTP 202 asynchronous response branch requiring contract verification.',
    recommendedTests: [
      'Verify client handling of 202 queued payment receipts',
    ],
  },
  {
    id: 'f-retry-handler',
    repoId: 'payment-service',
    filePath: 'src/utils/RetryHandler.ts',
    fileName: 'RetryHandler.ts',
    fileType: 'Utility',
    riskScore: 61,
    riskTier: 'Medium',
    churn30d: 8,
    recentCommitCount: 3,
    lastModified: '3d ago',
    requiresTesting: false,
    changeTrend: [66, 65, 64, 62, 61, 61],
    riskFactors: [
      { label: 'Shared Utility Reach', impact: 0.19, detail: 'Imported by 7 async dispatchers' },
      { label: 'Null Guard Fix', impact: -0.11, detail: 'Defensive optional chaining added' },
    ],
    relatedCommits: [
      { hash: '9a24d11', message: 'fix: resolve null reference in transaction handler', date: 'Yesterday', riskTier: 'Medium' },
    ],
    explanation:
      'Risk is stabilizing following recent defensive null-guard cleanup and paired unit test additions.',
    recommendedTests: [
      'Confirm undefined context regression test remains green',
    ],
  },
  {
    id: 'f-payment-spec',
    repoId: 'payment-service',
    filePath: 'tests/payments/PaymentService.spec.ts',
    fileName: 'PaymentService.spec.ts',
    fileType: 'Test',
    riskScore: 22,
    riskTier: 'Low',
    churn30d: 7,
    recentCommitCount: 4,
    lastModified: '6h ago',
    requiresTesting: false,
    changeTrend: [20, 21, 24, 23, 22, 22],
    riskFactors: [
      { label: 'Test Isolation', impact: -0.24, detail: 'Zero production runtime dependencies' },
      { label: 'Assertion Coverage', impact: -0.12, detail: 'Expands regression safety net' },
    ],
    relatedCommits: [
      { hash: '9a24d11', message: 'fix: resolve null reference in transaction handler', date: 'Yesterday', riskTier: 'Medium' },
    ],
    explanation:
      'Test suite updates carry minimal defect risk and reduce overall commit exposure.',
    recommendedTests: ['Run full unit suite in CI'],
  },
  {
    id: 'f-waitlist-reconciler',
    repoId: 'campus-platform',
    filePath: 'src/enrollment/WaitlistReconciler.ts',
    fileName: 'WaitlistReconciler.ts',
    fileType: 'Service',
    riskScore: 79,
    riskTier: 'High',
    churn30d: 13,
    recentCommitCount: 5,
    lastModified: '42m ago',
    requiresTesting: true,
    changeTrend: [50, 58, 63, 70, 75, 79],
    riskFactors: [
      { label: 'Concurrency Lock Logic', impact: 0.29, detail: 'Seat promotion race conditions possible' },
      { label: '30-Day Churn', impact: 0.21, detail: '13 edits during registration prep' },
    ],
    relatedCommits: [
      { hash: '4c91b0a', message: 'feat: introduce course enrollment validation', date: '42m ago', riskTier: 'Medium' },
    ],
    explanation:
      'High risk stems from concurrent seat lock acquisition during peak enrollment windows.',
    recommendedTests: [
      'Simulate parallel seat promotions under 1-seat capacity',
    ],
  },
  {
    id: 'f-room-allocator',
    repoId: 'campus-platform',
    filePath: 'src/scheduling/RoomAllocator.py',
    fileName: 'RoomAllocator.py',
    fileType: 'Service',
    riskScore: 71,
    riskTier: 'High',
    churn30d: 10,
    recentCommitCount: 4,
    lastModified: '5h ago',
    requiresTesting: true,
    changeTrend: [48, 54, 61, 66, 69, 71],
    riskFactors: [
      { label: 'Interval Boundary Change', impact: 0.26, detail: 'Overlap comparison inequality updated' },
      { label: 'Schedule Coupling', impact: 0.18, detail: 'Impacts room booking & exam calendar' },
    ],
    relatedCommits: [
      { hash: '7f02e88', message: 'fix: prevent overlapping room slot allocation', date: '5h ago', riskTier: 'High' },
    ],
    explanation:
      'Boundary predicate edits in RoomAllocator.py require edge-case verification for adjacent lab schedules.',
    recommendedTests: ['Verify adjacent back-to-back room bookings do not conflict'],
  },
  {
    id: 'f-pkce-handler',
    repoId: 'authentication-api',
    filePath: 'src/oauth/PkceCallbackHandler.go',
    fileName: 'PkceCallbackHandler.go',
    fileType: 'Auth',
    riskScore: 62,
    riskTier: 'Medium',
    churn30d: 7,
    recentCommitCount: 3,
    lastModified: 'Yesterday',
    requiresTesting: true,
    changeTrend: [55, 57, 60, 61, 62, 62],
    riskFactors: [
      { label: 'Auth Entrypoint Exposure', impact: 0.22, detail: 'Public OAuth callback validation path' },
      { label: 'Paired Regression Specs', impact: -0.14, detail: 'Boundary length specs added' },
    ],
    relatedCommits: [
      { hash: '5e18a04', message: 'test: add PKCE verifier length regression specs', date: 'Yesterday', riskTier: 'Low' },
    ],
    explanation:
      'Medium baseline because it sits on a critical auth path, offset by high unit test parity.',
    recommendedTests: ['Test 42-char and 129-char invalid verifier rejections'],
  },
  {
    id: 'f-jwks-cache',
    repoId: 'authentication-api',
    filePath: 'src/jwks/KeyRotationCache.ts',
    fileName: 'KeyRotationCache.ts',
    fileType: 'Utility',
    riskScore: 31,
    riskTier: 'Low',
    churn30d: 4,
    recentCommitCount: 2,
    lastModified: '1h ago',
    requiresTesting: false,
    changeTrend: [34, 33, 32, 31, 31, 31],
    riskFactors: [
      { label: 'Small Isolated Diff', impact: 0.08, detail: 'Jitter offset addition only' },
      { label: 'Historical Stability', impact: -0.18, detail: 'Zero defect commits in 90 days' },
    ],
    relatedCommits: [
      { hash: '2d7e31f', message: 'chore: cache JWKS rotation metadata with jitter backoff', date: '1h ago', riskTier: 'Low' },
    ],
    explanation:
      'Low risk due to stable history and narrow, localized TTL jitter change.',
    recommendedTests: ['Standard cache expiry assertion'],
  },
];
