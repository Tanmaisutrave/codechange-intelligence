import type { RiskTier } from './dashboardData';

export interface AnalysisHistoryRecord {
  id: string;
  repoId: string;
  repositoryName: string;
  branch: string;
  commitHash: string;
  analysisDate: string;
  timestampMs: number;
  filesAnalyzed: number;
  highRiskFileCount: number;
  riskScore: number;
  riskTier: RiskTier;
  status: 'Completed (Demo)' | 'Flagged (Demo)';
  riskDistribution: {
    critical: number;
    high: number;
    medium: number;
    low: number;
  };
  highRiskFiles: string[];
  mainRiskFactors: string[];
  recommendedSteps: string[];
}

export const DEMO_ANALYSIS_HISTORY: AnalysisHistoryRecord[] = [
  {
    id: 'ANL-2412',
    repoId: 'payment-service',
    repositoryName: 'payment-service',
    branch: 'main',
    commitHash: '8f4a92c',
    analysisDate: 'Dec 06 · 14:10',
    timestampMs: 1796546400000,
    filesAnalyzed: 12,
    highRiskFileCount: 3,
    riskScore: 78,
    riskTier: 'High',
    status: 'Flagged (Demo)',
    riskDistribution: { critical: 1, high: 2, medium: 4, low: 5 },
    highRiskFiles: [
      'src/payments/PaymentService.ts',
      'src/api/CheckoutController.ts',
    ],
    mainRiskFactors: [
      '30-day churn velocity in PaymentService.ts (+19 edits)',
      'Downstream coupling to fallback queue & checkout controller',
      'New unguarded retry bypass branch',
    ],
    recommendedSteps: [
      'Run concurrent idempotency capture tests before merge',
      'Audit CheckoutController HTTP 202 response handling',
    ],
  },
  {
    id: 'ANL-2411',
    repoId: 'campus-platform',
    repositoryName: 'campus-platform',
    branch: 'develop',
    commitHash: '4c91b0a',
    analysisDate: 'Dec 06 · 13:20',
    timestampMs: 1796543400000,
    filesAnalyzed: 8,
    highRiskFileCount: 1,
    riskScore: 68,
    riskTier: 'Medium',
    status: 'Completed (Demo)',
    riskDistribution: { critical: 0, high: 1, medium: 4, low: 3 },
    highRiskFiles: ['src/enrollment/WaitlistReconciler.ts'],
    mainRiskFactors: [
      'Concurrent seat-lock acquisition added in WaitlistReconciler.ts',
      'Moderate recent churn ahead of registration window',
    ],
    recommendedSteps: [
      'Simulate parallel waitlist promotions on 1-seat courses',
    ],
  },
  {
    id: 'ANL-2410',
    repoId: 'payment-service',
    repositoryName: 'payment-service',
    branch: 'main',
    commitHash: '6b12d9e',
    analysisDate: 'Dec 06 · 12:18',
    timestampMs: 1796539680000,
    filesAnalyzed: 7,
    highRiskFileCount: 2,
    riskScore: 86,
    riskTier: 'Critical',
    status: 'Flagged (Demo)',
    riskDistribution: { critical: 1, high: 1, medium: 2, low: 3 },
    highRiskFiles: ['src/auth/TokenValidator.ts'],
    mainRiskFactors: [
      '3 prior bug-fix commits on TokenValidator.ts in 45 days',
      '11 API routes rely on token expiry verification',
    ],
    recommendedSteps: [
      'Verify negative and positive clock-skew boundary assertions',
      'Test revocation store outage fallback',
    ],
  },
  {
    id: 'ANL-2409',
    repoId: 'authentication-api',
    repositoryName: 'authentication-api',
    branch: 'main',
    commitHash: '2d7e31f',
    analysisDate: 'Dec 06 · 11:05',
    timestampMs: 1796535300000,
    filesAnalyzed: 3,
    highRiskFileCount: 0,
    riskScore: 28,
    riskTier: 'Low',
    status: 'Completed (Demo)',
    riskDistribution: { critical: 0, high: 0, medium: 1, low: 2 },
    highRiskFiles: ['src/jwks/KeyRotationCache.ts'],
    mainRiskFactors: [
      'Small localized TTL jitter adjustment',
      'Strong historical stability (0 recent defects)',
    ],
    recommendedSteps: ['Standard CI unit verification sufficient'],
  },
  {
    id: 'ANL-2408',
    repoId: 'payment-service',
    repositoryName: 'payment-service',
    branch: 'release/v4.2',
    commitHash: '3c19e0b',
    analysisDate: 'Dec 06 · 09:30',
    timestampMs: 1796529600000,
    filesAnalyzed: 4,
    highRiskFileCount: 1,
    riskScore: 74,
    riskTier: 'High',
    status: 'Flagged (Demo)',
    riskDistribution: { critical: 0, high: 1, medium: 2, low: 1 },
    highRiskFiles: ['src/database/ConnectionPool.ts'],
    mainRiskFactors: [
      'Modified acquire timeout & read-replica selection',
      'High fan-in across persistence consumers',
    ],
    recommendedSteps: [
      'Run connection exhaustion soak test before release tag',
    ],
  },
  {
    id: 'ANL-2407',
    repoId: 'campus-platform',
    repositoryName: 'campus-platform',
    branch: 'develop',
    commitHash: '7f02e88',
    analysisDate: 'Dec 06 · 08:50',
    timestampMs: 1796527200000,
    filesAnalyzed: 5,
    highRiskFileCount: 1,
    riskScore: 71,
    riskTier: 'High',
    status: 'Flagged (Demo)',
    riskDistribution: { critical: 0, high: 1, medium: 2, low: 2 },
    highRiskFiles: ['src/scheduling/RoomAllocator.py'],
    mainRiskFactors: [
      'Interval overlap inequality modified in RoomAllocator.py',
      'Coupled to exam & lab scheduling consumers',
    ],
    recommendedSteps: ['Verify adjacent lab booking boundary tests'],
  },
  {
    id: 'ANL-2406',
    repoId: 'payment-service',
    repositoryName: 'payment-service',
    branch: 'feat/idempotency-retry',
    commitHash: '9a24d11',
    analysisDate: 'Dec 05 · 17:45',
    timestampMs: 1796472900000,
    filesAnalyzed: 3,
    highRiskFileCount: 0,
    riskScore: 58,
    riskTier: 'Medium',
    status: 'Completed (Demo)',
    riskDistribution: { critical: 0, high: 0, medium: 2, low: 1 },
    highRiskFiles: ['src/utils/RetryHandler.ts'],
    mainRiskFactors: [
      'Defensive null guard in shared RetryHandler utility',
      'Paired with unit regression specs',
    ],
    recommendedSteps: ['Confirm undefined retryContext spec remains green'],
  },
  {
    id: 'ANL-2405',
    repoId: 'authentication-api',
    repositoryName: 'authentication-api',
    branch: 'fix/pkce-verifier',
    commitHash: '5e18a04',
    analysisDate: 'Dec 05 · 15:20',
    timestampMs: 1796464200000,
    filesAnalyzed: 2,
    highRiskFileCount: 0,
    riskScore: 19,
    riskTier: 'Low',
    status: 'Completed (Demo)',
    riskDistribution: { critical: 0, high: 0, medium: 0, low: 2 },
    highRiskFiles: ['src/oauth/PkceCallbackHandler.go'],
    mainRiskFactors: [
      'Test-heavy PKCE length boundary assertion update',
      'Low blast radius',
    ],
    recommendedSteps: ['Verify Go CI test suite'],
  },
];
