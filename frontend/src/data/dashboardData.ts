export type DateRangeKey = '7d' | '30d' | '90d';

export type RiskTier = 'Critical' | 'High' | 'Medium' | 'Low';

export type ReviewStatus = 'Needs Review' | 'Queued' | 'Verified';

export interface DateRangeOption {
  key: DateRangeKey;
  label: string;
  shortLabel: string;
}

export interface DashboardMetrics {
  overallRiskScore: number;
  riskStatus: 'Critical' | 'Elevated' | 'Moderate' | 'Controlled';
  riskDeltaLabel: string;
  commitsAnalyzed: number;
  commitsDeltaPercent: number;
  commitsSparkline: number[];
  filesAtHighRisk: number;
  highRiskFilesNote: string;
  changesRequiringReview: number;
  reviewPriorityNote: string;
}

export interface RiskDistributionEntry {
  tier: RiskTier;
  count: number;
  percentage: number;
  color: string;
}

export interface TimeSeriesPoint {
  label: string;
  commits: number;
  avgRisk: number;
}

export interface HighRiskFileRecord {
  id: string;
  filePath: string;
  riskScore: number;
  riskLevel: RiskTier;
  changes: number;
  lastModified: string;
  reviewStatus: ReviewStatus;
}

export interface RecentAnalysisRecord {
  id: string;
  commitHash: string;
  message: string;
  author: string;
  timestamp: string;
  filesChanged: number;
  riskScore: number;
  riskLevel: RiskTier;
}

export interface RangeSlice {
  metrics: DashboardMetrics;
  distribution: RiskDistributionEntry[];
  distributionInterpretation: string;
  series: TimeSeriesPoint[];
}

export interface RepoDashboardData {
  repoId: string;
  ranges: Record<DateRangeKey, RangeSlice>;
  highRiskFiles: HighRiskFileRecord[];
  recentAnalyses: RecentAnalysisRecord[];
}

export const DATE_RANGE_OPTIONS: DateRangeOption[] = [
  { key: '7d', label: 'Last 7 days', shortLabel: '7D' },
  { key: '30d', label: 'Last 30 days', shortLabel: '30D' },
  { key: '90d', label: 'Last 90 days', shortLabel: '90D' },
];

export const RISK_TIER_COLORS: Record<RiskTier, string> = {
  Critical: '#D95749',
  High: '#C65E3D',
  Medium: '#D99442',
  Low: '#72947B',
};

export const DASHBOARD_QUICK_ACTIONS = [
  {
    to: '/app/repositories',
    index: '01',
    title: 'Analyze a repository',
    description: 'Configure repository scope, tracked branches, and sync readiness.',
    ctaLabel: 'Open Repositories',
  },
  {
    to: '/app/commits',
    index: '02',
    title: 'Review commit intelligence',
    description: 'Inspect commit risk drivers, diff complexity, and churn velocity.',
    ctaLabel: 'Open Commits',
  },
  {
    to: '/app/files',
    index: '03',
    title: 'Explore file risks',
    description: 'Prioritize fragile modules ranked by historical defect signals.',
    ctaLabel: 'Open File Explorer',
  },
  {
    to: '/app/model-insights',
    index: '04',
    title: 'Inspect model insights',
    description: 'Examine planned SHAP feature attribution and calibration transparency.',
    ctaLabel: 'Open Model Insights',
  },
];

export const REPO_DASHBOARD_DATA: Record<string, RepoDashboardData> = {
  'payment-service': {
    repoId: 'payment-service',
    ranges: {
      '7d': {
        metrics: {
          overallRiskScore: 76,
          riskStatus: 'Elevated',
          riskDeltaLabel: '+4 pts vs prior 7d',
          commitsAnalyzed: 64,
          commitsDeltaPercent: 14,
          commitsSparkline: [7, 9, 11, 8, 12, 9, 8],
          filesAtHighRisk: 9,
          highRiskFilesNote: 'Concentrated in auth & settlement',
          changesRequiringReview: 6,
          reviewPriorityNote: '2 critical priority diffs',
        },
        distribution: [
          { tier: 'Critical', count: 5, percentage: 8, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 14, percentage: 22, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 22, percentage: 34, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 23, percentage: 36, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          '30% of recent changes fall in Critical or High tiers due to rotating token and lock-registry refactors.',
        series: [
          { label: 'Mon', commits: 7, avgRisk: 64 },
          { label: 'Tue', commits: 9, avgRisk: 68 },
          { label: 'Wed', commits: 11, avgRisk: 79 },
          { label: 'Thu', commits: 8, avgRisk: 74 },
          { label: 'Fri', commits: 12, avgRisk: 81 },
          { label: 'Sat', commits: 9, avgRisk: 73 },
          { label: 'Sun', commits: 8, avgRisk: 76 },
        ],
      },
      '30d': {
        metrics: {
          overallRiskScore: 72,
          riskStatus: 'Elevated',
          riskDeltaLabel: '+6 pts vs prior 30d',
          commitsAnalyzed: 248,
          commitsDeltaPercent: 12,
          commitsSparkline: [28, 34, 42, 31, 46, 36, 31],
          filesAtHighRisk: 18,
          highRiskFilesNote: '5 modules above 75 threshold',
          changesRequiringReview: 12,
          reviewPriorityNote: '4 authentication & ledger diffs',
        },
        distribution: [
          { tier: 'Critical', count: 18, percentage: 7, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 52, percentage: 21, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 84, percentage: 34, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 94, percentage: 38, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Elevated risk clusters around high-churn settlement and token validation paths while test-only commits stay Low.',
        series: [
          { label: 'W1', commits: 44, avgRisk: 62 },
          { label: 'W2', commits: 56, avgRisk: 69 },
          { label: 'W3', commits: 49, avgRisk: 67 },
          { label: 'W4', commits: 61, avgRisk: 78 },
          { label: 'W5', commits: 38, avgRisk: 72 },
        ],
      },
      '90d': {
        metrics: {
          overallRiskScore: 65,
          riskStatus: 'Elevated',
          riskDeltaLabel: '+2 pts vs prior 90d',
          commitsAnalyzed: 712,
          commitsDeltaPercent: 8,
          commitsSparkline: [68, 74, 82, 79, 91, 88, 76],
          filesAtHighRisk: 27,
          highRiskFilesNote: '3 persistent hotspot clusters',
          changesRequiringReview: 19,
          reviewPriorityNote: 'Across 6 core subsystems',
        },
        distribution: [
          { tier: 'Critical', count: 42, percentage: 6, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 136, percentage: 19, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 242, percentage: 34, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 292, percentage: 41, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Quarter-level baseline shows 75% of commits remain Low or Medium, with risk spikes aligned to major release windows.',
        series: [
          { label: 'Sep 15', commits: 96, avgRisk: 58 },
          { label: 'Oct 01', commits: 112, avgRisk: 61 },
          { label: 'Oct 15', commits: 128, avgRisk: 68 },
          { label: 'Nov 01', commits: 118, avgRisk: 63 },
          { label: 'Nov 15', commits: 134, avgRisk: 74 },
          { label: 'Dec 01', commits: 124, avgRisk: 72 },
        ],
      },
    },
    highRiskFiles: [
      {
        id: 'ps-1',
        filePath: 'src/payments/PaymentService.ts',
        riskScore: 88,
        riskLevel: 'Critical',
        changes: 19,
        lastModified: '2h ago',
        reviewStatus: 'Needs Review',
      },
      {
        id: 'ps-2',
        filePath: 'src/auth/TokenValidator.ts',
        riskScore: 82,
        riskLevel: 'Critical',
        changes: 14,
        lastModified: '18m ago',
        reviewStatus: 'Needs Review',
      },
      {
        id: 'ps-3',
        filePath: 'src/database/ConnectionPool.ts',
        riskScore: 74,
        riskLevel: 'High',
        changes: 11,
        lastModified: '1d ago',
        reviewStatus: 'Queued',
      },
      {
        id: 'ps-4',
        filePath: 'src/api/CheckoutController.ts',
        riskScore: 68,
        riskLevel: 'Medium',
        changes: 9,
        lastModified: '2d ago',
        reviewStatus: 'Queued',
      },
      {
        id: 'ps-5',
        filePath: 'src/utils/RetryHandler.ts',
        riskScore: 61,
        riskLevel: 'Medium',
        changes: 8,
        lastModified: '3d ago',
        reviewStatus: 'Verified',
      },
    ],
    recentAnalyses: [
      {
        id: 'ps-c1',
        commitHash: '8f4a92c',
        message: 'refactor(auth): tighten rotating token window & revocation check',
        author: 'e.vasquez',
        timestamp: '18m ago',
        filesChanged: 12,
        riskScore: 78,
        riskLevel: 'High',
      },
      {
        id: 'ps-c2',
        commitHash: '6b12d9e',
        message: 'fix(payments): guard idempotent capture timeout during shard failover',
        author: 'm.kovacs',
        timestamp: '2h ago',
        filesChanged: 7,
        riskScore: 86,
        riskLevel: 'Critical',
      },
      {
        id: 'ps-c3',
        commitHash: '3c19e0b',
        message: 'fix(codec): guard variable-length ISO8583 frame bounds',
        author: 'r.nadar',
        timestamp: '5h ago',
        filesChanged: 4,
        riskScore: 58,
        riskLevel: 'Medium',
      },
      {
        id: 'ps-c4',
        commitHash: '9a24d11',
        message: 'test(ledger): expand idempotency lock expiry assertions',
        author: 'm.kovacs',
        timestamp: '1d ago',
        filesChanged: 3,
        riskScore: 24,
        riskLevel: 'Low',
      },
    ],
  },
  'campus-platform': {
    repoId: 'campus-platform',
    ranges: {
      '7d': {
        metrics: {
          overallRiskScore: 58,
          riskStatus: 'Moderate',
          riskDeltaLabel: '-3 pts vs prior 7d',
          commitsAnalyzed: 48,
          commitsDeltaPercent: 6,
          commitsSparkline: [6, 8, 7, 9, 6, 7, 5],
          filesAtHighRisk: 6,
          highRiskFilesNote: 'Mostly scheduling & waitlist',
          changesRequiringReview: 5,
          reviewPriorityNote: '2 concurrency diffs flagged',
        },
        distribution: [
          { tier: 'Critical', count: 2, percentage: 4, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 8, percentage: 17, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 18, percentage: 37, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 20, percentage: 42, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Moderate risk overall, with elevated scores isolated to semester waitlist reconciliation logic.',
        series: [
          { label: 'Mon', commits: 6, avgRisk: 54 },
          { label: 'Tue', commits: 8, avgRisk: 59 },
          { label: 'Wed', commits: 7, avgRisk: 56 },
          { label: 'Thu', commits: 9, avgRisk: 63 },
          { label: 'Fri', commits: 6, avgRisk: 57 },
          { label: 'Sat', commits: 7, avgRisk: 55 },
          { label: 'Sun', commits: 5, avgRisk: 58 },
        ],
      },
      '30d': {
        metrics: {
          overallRiskScore: 54,
          riskStatus: 'Moderate',
          riskDeltaLabel: '-4 pts vs prior 30d',
          commitsAnalyzed: 184,
          commitsDeltaPercent: 9,
          commitsSparkline: [22, 27, 25, 31, 28, 26, 25],
          filesAtHighRisk: 11,
          highRiskFilesNote: '3 enrollment queue modules',
          changesRequiringReview: 8,
          reviewPriorityNote: 'Standard peer review queue',
        },
        distribution: [
          { tier: 'Critical', count: 7, percentage: 4, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 29, percentage: 16, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 68, percentage: 37, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 80, percentage: 43, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          '80% of commits classify as Medium or Low, indicating contained blast radius outside enrollment state transitions.',
        series: [
          { label: 'W1', commits: 32, avgRisk: 51 },
          { label: 'W2', commits: 39, avgRisk: 56 },
          { label: 'W3', commits: 41, avgRisk: 58 },
          { label: 'W4', commits: 38, avgRisk: 53 },
          { label: 'W5', commits: 34, avgRisk: 52 },
        ],
      },
      '90d': {
        metrics: {
          overallRiskScore: 51,
          riskStatus: 'Moderate',
          riskDeltaLabel: 'Stable vs prior 90d',
          commitsAnalyzed: 530,
          commitsDeltaPercent: 4,
          commitsSparkline: [52, 58, 61, 55, 64, 59, 54],
          filesAtHighRisk: 16,
          highRiskFilesNote: 'Concentrated pre-registration',
          changesRequiringReview: 11,
          reviewPriorityNote: 'Low backlog exposure',
        },
        distribution: [
          { tier: 'Critical', count: 16, percentage: 3, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 80, percentage: 15, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 196, percentage: 37, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 238, percentage: 45, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Longer window reflects steady stabilization after fall term registration hotfixes settled.',
        series: [
          { label: 'Sep 15', commits: 82, avgRisk: 59 },
          { label: 'Oct 01', commits: 94, avgRisk: 54 },
          { label: 'Oct 15', commits: 88, avgRisk: 51 },
          { label: 'Nov 01', commits: 85, avgRisk: 49 },
          { label: 'Nov 15', commits: 92, avgRisk: 52 },
          { label: 'Dec 01', commits: 89, avgRisk: 50 },
        ],
      },
    },
    highRiskFiles: [
      {
        id: 'cp-1',
        filePath: 'src/enrollment/WaitlistReconciler.ts',
        riskScore: 79,
        riskLevel: 'High',
        changes: 13,
        lastModified: '42m ago',
        reviewStatus: 'Needs Review',
      },
      {
        id: 'cp-2',
        filePath: 'src/scheduling/RoomAllocator.py',
        riskScore: 71,
        riskLevel: 'High',
        changes: 10,
        lastModified: '5h ago',
        reviewStatus: 'Queued',
      },
      {
        id: 'cp-3',
        filePath: 'src/grading/TranscriptExport.ts',
        riskScore: 56,
        riskLevel: 'Medium',
        changes: 7,
        lastModified: '2d ago',
        reviewStatus: 'Queued',
      },
      {
        id: 'cp-4',
        filePath: 'src/webhooks/SemesterSync.ts',
        riskScore: 49,
        riskLevel: 'Medium',
        changes: 6,
        lastModified: '4d ago',
        reviewStatus: 'Verified',
      },
      {
        id: 'cp-5',
        filePath: 'src/catalog/CourseSearchIndex.ts',
        riskScore: 34,
        riskLevel: 'Low',
        changes: 4,
        lastModified: '6d ago',
        reviewStatus: 'Verified',
      },
    ],
    recentAnalyses: [
      {
        id: 'cp-c1',
        commitHash: '4c91b0a',
        message: 'feat(enrollment): queue concurrent course waitlist reconciler',
        author: 's.lin',
        timestamp: '42m ago',
        filesChanged: 8,
        riskScore: 68,
        riskLevel: 'Medium',
      },
      {
        id: 'cp-c2',
        commitHash: '7f02e88',
        message: 'fix(schedule): prevent overlapping room slot allocation',
        author: 'a.patel',
        timestamp: '5h ago',
        filesChanged: 5,
        riskScore: 72,
        riskLevel: 'High',
      },
      {
        id: 'cp-c3',
        commitHash: '1b60c3d',
        message: 'docs(api): annotate semester rollover webhooks',
        author: 's.lin',
        timestamp: '1d ago',
        filesChanged: 2,
        riskScore: 18,
        riskLevel: 'Low',
      },
    ],
  },
  'authentication-api': {
    repoId: 'authentication-api',
    ranges: {
      '7d': {
        metrics: {
          overallRiskScore: 31,
          riskStatus: 'Controlled',
          riskDeltaLabel: '-5 pts vs prior 7d',
          commitsAnalyzed: 31,
          commitsDeltaPercent: -4,
          commitsSparkline: [5, 4, 6, 4, 5, 3, 4],
          filesAtHighRisk: 2,
          highRiskFilesNote: 'Isolated to OAuth callback',
          changesRequiringReview: 2,
          reviewPriorityNote: 'Routine security check',
        },
        distribution: [
          { tier: 'Critical', count: 0, percentage: 0, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 2, percentage: 6, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 8, percentage: 26, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 21, percentage: 68, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Controlled change risk: 68% of commits are test additions or small configuration updates.',
        series: [
          { label: 'Mon', commits: 5, avgRisk: 34 },
          { label: 'Tue', commits: 4, avgRisk: 29 },
          { label: 'Wed', commits: 6, avgRisk: 36 },
          { label: 'Thu', commits: 4, avgRisk: 28 },
          { label: 'Fri', commits: 5, avgRisk: 31 },
          { label: 'Sat', commits: 3, avgRisk: 25 },
          { label: 'Sun', commits: 4, avgRisk: 29 },
        ],
      },
      '30d': {
        metrics: {
          overallRiskScore: 28,
          riskStatus: 'Controlled',
          riskDeltaLabel: '-7 pts vs prior 30d',
          commitsAnalyzed: 118,
          commitsDeltaPercent: -6,
          commitsSparkline: [18, 16, 19, 15, 17, 16, 17],
          filesAtHighRisk: 3,
          highRiskFilesNote: 'Stable cryptographic core',
          changesRequiringReview: 4,
          reviewPriorityNote: 'Low review backlog',
        },
        distribution: [
          { tier: 'Critical', count: 1, percentage: 1, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 7, percentage: 6, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 28, percentage: 24, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 82, percentage: 69, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Strong module familiarity and high unit-test ratio keep overall defect risk well controlled.',
        series: [
          { label: 'W1', commits: 24, avgRisk: 32 },
          { label: 'W2', commits: 26, avgRisk: 30 },
          { label: 'W3', commits: 22, avgRisk: 27 },
          { label: 'W4', commits: 25, avgRisk: 29 },
          { label: 'W5', commits: 21, avgRisk: 24 },
        ],
      },
      '90d': {
        metrics: {
          overallRiskScore: 33,
          riskStatus: 'Controlled',
          riskDeltaLabel: '-2 pts vs prior 90d',
          commitsAnalyzed: 342,
          commitsDeltaPercent: 3,
          commitsSparkline: [36, 39, 34, 38, 35, 33, 31],
          filesAtHighRisk: 5,
          highRiskFilesNote: 'Minimal structural drift',
          changesRequiringReview: 6,
          reviewPriorityNote: 'Routine audit cadence',
        },
        distribution: [
          { tier: 'Critical', count: 3, percentage: 1, color: RISK_TIER_COLORS.Critical },
          { tier: 'High', count: 24, percentage: 7, color: RISK_TIER_COLORS.High },
          { tier: 'Medium', count: 89, percentage: 26, color: RISK_TIER_COLORS.Medium },
          { tier: 'Low', count: 226, percentage: 66, color: RISK_TIER_COLORS.Low },
        ],
        distributionInterpretation:
          'Consistent test pairing across PKCE and JWKS modules keeps defect correlation low over 90 days.',
        series: [
          { label: 'Sep 15', commits: 56, avgRisk: 38 },
          { label: 'Oct 01', commits: 62, avgRisk: 35 },
          { label: 'Oct 15', commits: 58, avgRisk: 33 },
          { label: 'Nov 01', commits: 54, avgRisk: 31 },
          { label: 'Nov 15', commits: 59, avgRisk: 30 },
          { label: 'Dec 01', commits: 53, avgRisk: 28 },
        ],
      },
    },
    highRiskFiles: [
      {
        id: 'aa-1',
        filePath: 'src/oauth/PkceCallbackHandler.go',
        riskScore: 62,
        riskLevel: 'Medium',
        changes: 7,
        lastModified: '2d ago',
        reviewStatus: 'Queued',
      },
      {
        id: 'aa-2',
        filePath: 'src/jwks/KeyRotationCache.ts',
        riskScore: 44,
        riskLevel: 'Medium',
        changes: 5,
        lastModified: '1h ago',
        reviewStatus: 'Verified',
      },
      {
        id: 'aa-3',
        filePath: 'src/session/CookiePolicy.go',
        riskScore: 37,
        riskLevel: 'Low',
        changes: 4,
        lastModified: '3d ago',
        reviewStatus: 'Verified',
      },
      {
        id: 'aa-4',
        filePath: 'src/middleware/RateLimiter.ts',
        riskScore: 29,
        riskLevel: 'Low',
        changes: 3,
        lastModified: '5d ago',
        reviewStatus: 'Verified',
      },
    ],
    recentAnalyses: [
      {
        id: 'aa-c1',
        commitHash: '2d7e31f',
        message: 'chore(jwks): cache key rotation metadata with jitter backoff',
        author: 'k.omar',
        timestamp: '1h ago',
        filesChanged: 3,
        riskScore: 28,
        riskLevel: 'Low',
      },
      {
        id: 'aa-c2',
        commitHash: '5e18a04',
        message: 'test(oauth): add PKCE verifier length regression specs',
        author: 'k.omar',
        timestamp: '9h ago',
        filesChanged: 2,
        riskScore: 19,
        riskLevel: 'Low',
      },
      {
        id: 'aa-c3',
        commitHash: '6d94f22',
        message: 'fix(session): normalize cookie SameSite policy header',
        author: 'e.vasquez',
        timestamp: '2d ago',
        filesChanged: 4,
        riskScore: 46,
        riskLevel: 'Medium',
      },
    ],
  },
};
