import type { RiskTier } from './dashboardData';

export interface RepositoryScanRecord {
  id: string;
  repoId: string;
  repositoryName: string;
  branch: string;
  date: string;
  filesAnalyzed: number;
  riskScore: number;
  status: 'Completed (Demo)' | 'Flagged (Demo)';
}

export interface RepositoryRecord {
  id: string;
  name: string;
  owner: string;
  language: string;
  defaultBranch: string;
  branches: string[];
  fileCount: number;
  commitsAnalyzed: number;
  lastScanDate: string;
  overallRiskScore: number;
  riskStatus: RiskTier;
  healthLabel: 'Needs Attention' | 'Moderate' | 'Healthy';
  isUserAddedDemo?: boolean;
  latestCommit: {
    hash: string;
    message: string;
    author: string;
    timestamp: string;
  };
  riskDistribution: {
    critical: number;
    high: number;
    medium: number;
    low: number;
  };
  highRiskFiles: Array<{
    path: string;
    riskScore: number;
    riskTier: RiskTier;
  }>;
  previousScans: RepositoryScanRecord[];
}

export const INITIAL_REPOSITORIES: RepositoryRecord[] = [
  {
    id: 'payment-service',
    name: 'payment-service',
    owner: 'acme-core',
    language: 'TypeScript',
    defaultBranch: 'main',
    branches: ['main', 'release/v4.2', 'feat/idempotency-retry'],
    fileCount: 148,
    commitsAnalyzed: 248,
    lastScanDate: 'Today, 14:10',
    overallRiskScore: 72,
    riskStatus: 'High',
    healthLabel: 'Needs Attention',
    latestCommit: {
      hash: '8f4a92c',
      message: 'refactor: update payment processing flow',
      author: 'e.vasquez',
      timestamp: '18m ago',
    },
    riskDistribution: {
      critical: 18,
      high: 52,
      medium: 84,
      low: 94,
    },
    highRiskFiles: [
      { path: 'src/payments/PaymentService.ts', riskScore: 88, riskTier: 'Critical' },
      { path: 'src/auth/TokenValidator.ts', riskScore: 82, riskTier: 'Critical' },
      { path: 'src/database/ConnectionPool.ts', riskScore: 74, riskTier: 'High' },
    ],
    previousScans: [
      {
        id: 'scan-ps-1',
        repoId: 'payment-service',
        repositoryName: 'payment-service',
        branch: 'main',
        date: 'Today, 14:10',
        filesAnalyzed: 148,
        riskScore: 72,
        status: 'Flagged (Demo)',
      },
      {
        id: 'scan-ps-2',
        repoId: 'payment-service',
        repositoryName: 'payment-service',
        branch: 'release/v4.2',
        date: 'Yesterday, 19:40',
        filesAnalyzed: 146,
        riskScore: 68,
        status: 'Completed (Demo)',
      },
    ],
  },
  {
    id: 'campus-platform',
    name: 'campus-platform',
    owner: 'acme-edu',
    language: 'TypeScript / Python',
    defaultBranch: 'develop',
    branches: ['develop', 'main', 'feat/waitlist-reconciler'],
    fileCount: 214,
    commitsAnalyzed: 184,
    lastScanDate: 'Today, 12:35',
    overallRiskScore: 54,
    riskStatus: 'Medium',
    healthLabel: 'Moderate',
    latestCommit: {
      hash: '4c91b0a',
      message: 'feat: introduce course enrollment validation',
      author: 's.lin',
      timestamp: '42m ago',
    },
    riskDistribution: {
      critical: 7,
      high: 29,
      medium: 68,
      low: 80,
    },
    highRiskFiles: [
      { path: 'src/enrollment/WaitlistReconciler.ts', riskScore: 79, riskTier: 'High' },
      { path: 'src/scheduling/RoomAllocator.py', riskScore: 71, riskTier: 'High' },
      { path: 'src/grading/TranscriptExport.ts', riskScore: 56, riskTier: 'Medium' },
    ],
    previousScans: [
      {
        id: 'scan-cp-1',
        repoId: 'campus-platform',
        repositoryName: 'campus-platform',
        branch: 'develop',
        date: 'Today, 12:35',
        filesAnalyzed: 214,
        riskScore: 54,
        status: 'Completed (Demo)',
      },
      {
        id: 'scan-cp-2',
        repoId: 'campus-platform',
        repositoryName: 'campus-platform',
        branch: 'main',
        date: '2 days ago',
        filesAnalyzed: 210,
        riskScore: 49,
        status: 'Completed (Demo)',
      },
    ],
  },
  {
    id: 'authentication-api',
    name: 'authentication-api',
    owner: 'acme-core',
    language: 'Go / TypeScript',
    defaultBranch: 'main',
    branches: ['main', 'fix/pkce-verifier'],
    fileCount: 86,
    commitsAnalyzed: 118,
    lastScanDate: 'Today, 11:05',
    overallRiskScore: 28,
    riskStatus: 'Low',
    healthLabel: 'Healthy',
    latestCommit: {
      hash: '2d7e31f',
      message: 'chore: cache JWKS rotation metadata with jitter backoff',
      author: 'k.omar',
      timestamp: '1h ago',
    },
    riskDistribution: {
      critical: 1,
      high: 7,
      medium: 28,
      low: 82,
    },
    highRiskFiles: [
      { path: 'src/oauth/PkceCallbackHandler.go', riskScore: 62, riskTier: 'Medium' },
      { path: 'src/jwks/KeyRotationCache.ts', riskScore: 44, riskTier: 'Medium' },
    ],
    previousScans: [
      {
        id: 'scan-aa-1',
        repoId: 'authentication-api',
        repositoryName: 'authentication-api',
        branch: 'main',
        date: 'Today, 11:05',
        filesAnalyzed: 86,
        riskScore: 28,
        status: 'Completed (Demo)',
      },
      {
        id: 'scan-aa-2',
        repoId: 'authentication-api',
        repositoryName: 'authentication-api',
        branch: 'fix/pkce-verifier',
        date: '3 days ago',
        filesAnalyzed: 84,
        riskScore: 34,
        status: 'Completed (Demo)',
      },
    ],
  },
];

export const INITIAL_RECENT_SCANS: RepositoryScanRecord[] = [
  ...INITIAL_REPOSITORIES[0].previousScans.slice(0, 1),
  ...INITIAL_REPOSITORIES[1].previousScans.slice(0, 1),
  ...INITIAL_REPOSITORIES[2].previousScans.slice(0, 1),
  INITIAL_REPOSITORIES[0].previousScans[1],
];

export function scoreToRiskTier(score: number): RiskTier {
  if (score >= 80) return 'Critical';
  if (score >= 70) return 'High';
  if (score >= 40) return 'Medium';
  return 'Low';
}
