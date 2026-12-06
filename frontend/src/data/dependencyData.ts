import type { RiskTier } from './dashboardData';

export interface DependencyNodeRecord {
  id: string;
  repoId: string;
  filePath: string;
  fileName: string;
  layer: 'API' | 'Service' | 'Auth' | 'Persistence' | 'Utility' | 'Test';
  riskScore: number;
  riskTier: RiskTier;
  x: number;
  y: number;
  relatedCommits: string[];
  riskExplanation: string;
  recommendedTests: string[];
}

export interface DependencyEdgeRecord {
  id: string;
  repoId: string;
  from: string;
  to: string;
  relationship: 'imports' | 'calls' | 'persists' | 'verifies';
  critical?: boolean;
}

export const DEPENDENCY_TIER_COLORS: Record<RiskTier, string> = {
  Critical: '#D95749',
  High: '#D99442',
  Medium: '#C6A95D',
  Low: '#72947B',
};

export const DEMO_DEPENDENCY_NODES: DependencyNodeRecord[] = [
  // payment-service (6 nodes)
  {
    id: 'ps-checkout',
    repoId: 'payment-service',
    filePath: 'src/api/CheckoutController.ts',
    fileName: 'CheckoutController.ts',
    layer: 'API',
    riskScore: 68,
    riskTier: 'Medium',
    x: 110,
    y: 120,
    relatedCommits: ['8f4a92c'],
    riskExplanation:
      'Entrypoint HTTP handler propagating deferred 202 settlement responses from PaymentService.',
    recommendedTests: ['Verify 202 queued payment receipt contract tests'],
  },
  {
    id: 'ps-auth',
    repoId: 'payment-service',
    filePath: 'src/auth/TokenValidator.ts',
    fileName: 'TokenValidator.ts',
    layer: 'Auth',
    riskScore: 82,
    riskTier: 'Critical',
    x: 110,
    y: 280,
    relatedCommits: ['6b12d9e', '8f4a92c'],
    riskExplanation:
      'Shared token guard invoked prior to checkout & settlement actions; high historical defect sensitivity.',
    recommendedTests: [
      'Run clock-skew drift boundary tests',
      'Verify revocation store outage fallback',
    ],
  },
  {
    id: 'ps-payment',
    repoId: 'payment-service',
    filePath: 'src/payments/PaymentService.ts',
    fileName: 'PaymentService.ts',
    layer: 'Service',
    riskScore: 88,
    riskTier: 'Critical',
    x: 345,
    y: 195,
    relatedCommits: ['8f4a92c', '6b12d9e'],
    riskExplanation:
      'High-centrality settlement orchestrator bridging API controllers, retry handling, and connection pooling.',
    recommendedTests: [
      'Execute concurrent idempotency lock acquisition suite',
      'Simulate fallback queue deduplication under shard timeout',
    ],
  },
  {
    id: 'ps-retry',
    repoId: 'payment-service',
    filePath: 'src/utils/RetryHandler.ts',
    fileName: 'RetryHandler.ts',
    layer: 'Utility',
    riskScore: 61,
    riskTier: 'Medium',
    x: 560,
    y: 95,
    relatedCommits: ['9a24d11'],
    riskExplanation:
      'Shared exponential backoff utility imported across payment and queue dispatchers.',
    recommendedTests: ['Confirm undefined retryContext null-guard assertions'],
  },
  {
    id: 'ps-pool',
    repoId: 'payment-service',
    filePath: 'src/database/ConnectionPool.ts',
    fileName: 'ConnectionPool.ts',
    layer: 'Persistence',
    riskScore: 74,
    riskTier: 'High',
    x: 560,
    y: 295,
    relatedCommits: ['3c19e0b'],
    riskExplanation:
      'Core database connection pool; timeout or replica routing regressions cascade to all callers.',
    recommendedTests: [
      'Run connection exhaustion soak test',
      'Verify replica-to-primary failover',
    ],
  },
  {
    id: 'ps-spec',
    repoId: 'payment-service',
    filePath: 'tests/payments/PaymentService.spec.ts',
    fileName: 'PaymentService.spec.ts',
    layer: 'Test',
    riskScore: 22,
    riskTier: 'Low',
    x: 730,
    y: 195,
    relatedCommits: ['9a24d11'],
    riskExplanation:
      'Verification suite covering PaymentService and RetryHandler; zero runtime production blast radius.',
    recommendedTests: ['Run CI unit & integration suite'],
  },

  // campus-platform (4 nodes)
  {
    id: 'cp-waitlist',
    repoId: 'campus-platform',
    filePath: 'src/enrollment/WaitlistReconciler.ts',
    fileName: 'WaitlistReconciler.ts',
    layer: 'Service',
    riskScore: 79,
    riskTier: 'High',
    x: 190,
    y: 150,
    relatedCommits: ['4c91b0a'],
    riskExplanation:
      'Manages concurrent seat locks during course enrollment spikes; feeds scheduling & transcript updates.',
    recommendedTests: ['Test parallel seat promotions under 1-seat capacity'],
  },
  {
    id: 'cp-room',
    repoId: 'campus-platform',
    filePath: 'src/scheduling/RoomAllocator.py',
    fileName: 'RoomAllocator.py',
    layer: 'Service',
    riskScore: 71,
    riskTier: 'High',
    x: 440,
    y: 120,
    relatedCommits: ['7f02e88'],
    riskExplanation:
      'Interval overlap solver coupled to enrollment capacity and semester timetable exports.',
    recommendedTests: ['Verify adjacent lab slot boundaries do not collide'],
  },
  {
    id: 'cp-transcript',
    repoId: 'campus-platform',
    filePath: 'src/grading/TranscriptExport.ts',
    fileName: 'TranscriptExport.ts',
    layer: 'Utility',
    riskScore: 56,
    riskTier: 'Medium',
    x: 440,
    y: 280,
    relatedCommits: ['4c91b0a'],
    riskExplanation:
      'Consumes finalized course enrollment state for PDF and audit transcript generation.',
    recommendedTests: ['Verify export snapshot reflects promoted waitlist records'],
  },
  {
    id: 'cp-webhook',
    repoId: 'campus-platform',
    filePath: 'src/webhooks/SemesterSync.ts',
    fileName: 'SemesterSync.ts',
    layer: 'API',
    riskScore: 49,
    riskTier: 'Medium',
    x: 680,
    y: 200,
    relatedCommits: ['4c91b0a'],
    riskExplanation:
      'Dispatches downstream registrar notifications when room or enrollment states change.',
    recommendedTests: ['Validate webhook payload schema on rollover events'],
  },

  // authentication-api (4 nodes)
  {
    id: 'aa-pkce',
    repoId: 'authentication-api',
    filePath: 'src/oauth/PkceCallbackHandler.go',
    fileName: 'PkceCallbackHandler.go',
    layer: 'Auth',
    riskScore: 62,
    riskTier: 'Medium',
    x: 180,
    y: 195,
    relatedCommits: ['5e18a04'],
    riskExplanation:
      'Public OAuth callback verifier; validates code_verifier bounds before issuing tokens.',
    recommendedTests: ['Verify 43–128 char boundary rejection tests'],
  },
  {
    id: 'aa-jwks',
    repoId: 'authentication-api',
    filePath: 'src/jwks/KeyRotationCache.ts',
    fileName: 'KeyRotationCache.ts',
    layer: 'Utility',
    riskScore: 31,
    riskTier: 'Low',
    x: 430,
    y: 120,
    relatedCommits: ['2d7e31f'],
    riskExplanation:
      'Caches JWKS signing keys with jittered TTL; low churn and stable history.',
    recommendedTests: ['Confirm TTL jitter expiry unit test passes'],
  },
  {
    id: 'aa-cookie',
    repoId: 'authentication-api',
    filePath: 'src/session/CookiePolicy.go',
    fileName: 'CookiePolicy.go',
    layer: 'Auth',
    riskScore: 37,
    riskTier: 'Low',
    x: 430,
    y: 280,
    relatedCommits: ['5e18a04'],
    riskExplanation:
      'Enforces SameSite and Secure flags on issued session cookies.',
    recommendedTests: ['Verify cross-site cookie policy header tests'],
  },
  {
    id: 'aa-ratelimit',
    repoId: 'authentication-api',
    filePath: 'src/middleware/RateLimiter.ts',
    fileName: 'RateLimiter.ts',
    layer: 'API',
    riskScore: 29,
    riskTier: 'Low',
    x: 680,
    y: 195,
    relatedCommits: ['2d7e31f'],
    riskExplanation:
      'Token-bucket throttle protecting public token exchange endpoints.',
    recommendedTests: ['Check burst limit thresholds in integration tests'],
  },
];

export const DEMO_DEPENDENCY_EDGES: DependencyEdgeRecord[] = [
  // payment-service
  { id: 'e-ps-1', repoId: 'payment-service', from: 'ps-checkout', to: 'ps-payment', relationship: 'calls', critical: true },
  { id: 'e-ps-2', repoId: 'payment-service', from: 'ps-checkout', to: 'ps-auth', relationship: 'calls', critical: true },
  { id: 'e-ps-3', repoId: 'payment-service', from: 'ps-auth', to: 'ps-pool', relationship: 'persists', critical: true },
  { id: 'e-ps-4', repoId: 'payment-service', from: 'ps-payment', to: 'ps-retry', relationship: 'imports', critical: true },
  { id: 'e-ps-5', repoId: 'payment-service', from: 'ps-payment', to: 'ps-pool', relationship: 'persists', critical: true },
  { id: 'e-ps-6', repoId: 'payment-service', from: 'ps-spec', to: 'ps-payment', relationship: 'verifies' },
  { id: 'e-ps-7', repoId: 'payment-service', from: 'ps-spec', to: 'ps-retry', relationship: 'verifies' },

  // campus-platform
  { id: 'e-cp-1', repoId: 'campus-platform', from: 'cp-waitlist', to: 'cp-room', relationship: 'calls', critical: true },
  { id: 'e-cp-2', repoId: 'campus-platform', from: 'cp-waitlist', to: 'cp-transcript', relationship: 'calls' },
  { id: 'e-cp-3', repoId: 'campus-platform', from: 'cp-room', to: 'cp-webhook', relationship: 'calls', critical: true },
  { id: 'e-cp-4', repoId: 'campus-platform', from: 'cp-transcript', to: 'cp-webhook', relationship: 'imports' },

  // authentication-api
  { id: 'e-aa-1', repoId: 'authentication-api', from: 'aa-ratelimit', to: 'aa-pkce', relationship: 'calls' },
  { id: 'e-aa-2', repoId: 'authentication-api', from: 'aa-pkce', to: 'aa-jwks', relationship: 'imports' },
  { id: 'e-aa-3', repoId: 'authentication-api', from: 'aa-pkce', to: 'aa-cookie', relationship: 'calls' },
];

export function computeReachableIds(
  startId: string,
  edges: DependencyEdgeRecord[],
  depth: 1 | 2,
): {
  incomingIds: Set<string>;
  outgoingIds: Set<string>;
  allRelatedIds: Set<string>;
  relatedEdgeIds: Set<string>;
} {
  const incomingIds = new Set<string>();
  const outgoingIds = new Set<string>();
  const relatedEdgeIds = new Set<string>();

  // Traverse outgoing (dependencies of selected node)
  let frontierOut = [startId];
  for (let hop = 0; hop < depth; hop++) {
    const next: string[] = [];
    for (const nodeId of frontierOut) {
      for (const edge of edges) {
        if (edge.from === nodeId) {
          relatedEdgeIds.add(edge.id);
          if (!outgoingIds.has(edge.to) && edge.to !== startId) {
            outgoingIds.add(edge.to);
            next.push(edge.to);
          }
        }
      }
    }
    frontierOut = next;
  }

  // Traverse incoming (files that depend on selected node)
  let frontierIn = [startId];
  for (let hop = 0; hop < depth; hop++) {
    const next: string[] = [];
    for (const nodeId of frontierIn) {
      for (const edge of edges) {
        if (edge.to === nodeId) {
          relatedEdgeIds.add(edge.id);
          if (!incomingIds.has(edge.from) && edge.from !== startId) {
            incomingIds.add(edge.from);
            next.push(edge.from);
          }
        }
      }
    }
    frontierIn = next;
  }

  const allRelatedIds = new Set<string>([startId, ...incomingIds, ...outgoingIds]);
  return { incomingIds, outgoingIds, allRelatedIds, relatedEdgeIds };
}
