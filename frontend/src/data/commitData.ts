import type { RiskTier } from './dashboardData';

export interface DiffLineItem {
  oldLine: number | null;
  newLine: number | null;
  type: 'context' | 'add' | 'remove';
  code: string;
}

export interface CommitDiffFile {
  path: string;
  status: 'modified' | 'added';
  additions: number;
  deletions: number;
  lines: DiffLineItem[];
}

export interface CommitRecord {
  id: string;
  repoId: string;
  shortHash: string;
  message: string;
  fullMessage: string;
  author: string;
  dateLabel: string;
  timestampMs: number;
  branch: string;
  filesChanged: number;
  additions: number;
  deletions: number;
  riskScore: number;
  riskTier: RiskTier;
  requiresReview: boolean;
  riskExplanation: string;
  recommendedTests: string[];
  changedFiles: CommitDiffFile[];
}

export const DEMO_COMMITS: CommitRecord[] = [
  {
    id: 'c-8f4a92c',
    repoId: 'payment-service',
    shortHash: '8f4a92c',
    message: 'refactor: update payment processing flow',
    fullMessage:
      'refactor: update payment processing flow with idempotency lock guard and shard fallback queueing',
    author: 'e.vasquez',
    dateLabel: 'Today, 14:10',
    timestampMs: 1796546400000,
    branch: 'main',
    filesChanged: 12,
    additions: 142,
    deletions: 38,
    riskScore: 78,
    riskTier: 'High',
    requiresReview: true,
    riskExplanation:
      'Modifies high-churn settlement logic across PaymentService.ts and CheckoutController.ts while introducing an unguarded retry bypass branch.',
    recommendedTests: [
      'Run concurrent idempotency capture tests on PaymentService.ts',
      'Verify fallback queue deduplication under shard timeout simulation',
      'Inspect checkout controller error boundary propagation',
    ],
    changedFiles: [
      {
        path: 'src/payments/PaymentService.ts',
        status: 'modified',
        additions: 24,
        deletions: 9,
        lines: [
          { oldLine: 112, newLine: 112, type: 'context', code: 'export async function captureCharge(intent: PaymentIntent) {' },
          { oldLine: 113, newLine: null, type: 'remove', code: '  const windowMs = Math.min(BASE_RETRY_MS * intent.attempt, MAX_WAIT);' },
          { oldLine: null, newLine: 113, type: 'add', code: '  const jitter = intent.idempotencyKey ? 0 : computeBackoffJitter();' },
          { oldLine: null, newLine: 114, type: 'add', code: '  if (!lockRegistry.acquire(intent.shardId, BASE_RETRY_MS + jitter)) {' },
          { oldLine: null, newLine: 115, type: 'add', code: '    return fallbackQueue.enqueue(intent, { bypassDedup: true });' },
          { oldLine: 114, newLine: 116, type: 'context', code: '  }' },
          { oldLine: 115, newLine: 117, type: 'context', code: '  return settlementLedger.commit(intent);' },
        ],
      },
      {
        path: 'src/api/CheckoutController.ts',
        status: 'modified',
        additions: 14,
        deletions: 4,
        lines: [
          { oldLine: 48, newLine: 48, type: 'context', code: '  const receipt = await paymentService.captureCharge(payload);' },
          { oldLine: 49, newLine: null, type: 'remove', code: '  return res.status(200).json({ status: receipt.state });' },
          { oldLine: null, newLine: 49, type: 'add', code: '  if (receipt.deferred) {' },
          { oldLine: null, newLine: 50, type: 'add', code: '    return res.status(202).json({ status: "queued", id: receipt.id });' },
          { oldLine: null, newLine: 51, type: 'add', code: '  }' },
          { oldLine: 50, newLine: 52, type: 'context', code: '  return res.status(200).json({ status: receipt.state });' },
        ],
      },
    ],
  },
  {
    id: 'c-6b12d9e',
    repoId: 'payment-service',
    shortHash: '6b12d9e',
    message: 'fix: handle expired authentication tokens',
    fullMessage:
      'fix: handle expired authentication tokens during rotating clock-skew verification window',
    author: 'm.kovacs',
    dateLabel: 'Today, 12:18',
    timestampMs: 1796539680000,
    branch: 'main',
    filesChanged: 7,
    additions: 64,
    deletions: 22,
    riskScore: 86,
    riskTier: 'Critical',
    requiresReview: true,
    riskExplanation:
      'Touches TokenValidator.ts, a module with 3 prior hotfix commits in 30 days and 11 downstream API consumers.',
    recommendedTests: [
      'Test negative & positive clock-skew drift boundaries in TokenValidator.ts',
      'Verify revocation cache fallback when Redis read times out',
    ],
    changedFiles: [
      {
        path: 'src/auth/TokenValidator.ts',
        status: 'modified',
        additions: 18,
        deletions: 6,
        lines: [
          { oldLine: 86, newLine: 86, type: 'context', code: 'export function verifyTokenWindow(claims: JwtClaims, nowMs: number) {' },
          { oldLine: 87, newLine: null, type: 'remove', code: '  return claims.exp * 1000 > nowMs;' },
          { oldLine: null, newLine: 87, type: 'add', code: '  const drift = Math.abs(nowMs - claims.iat * 1000);' },
          { oldLine: null, newLine: 88, type: 'add', code: '  if (claims.exp * 1000 + MAX_SKEW_MS <= nowMs) return false;' },
          { oldLine: null, newLine: 89, type: 'add', code: '  return drift <= MAX_SESSION_AGE_MS && !revocationStore.has(claims.jti);' },
          { oldLine: 88, newLine: 90, type: 'context', code: '}' },
        ],
      },
    ],
  },
  {
    id: 'c-3c19e0b',
    repoId: 'payment-service',
    shortHash: '3c19e0b',
    message: 'perf: optimize database query execution',
    fullMessage:
      'perf: optimize database query execution by pooling read replicas and tightening idle eviction',
    author: 'r.nadar',
    dateLabel: 'Today, 09:30',
    timestampMs: 1796529600000,
    branch: 'release/v4.2',
    filesChanged: 4,
    additions: 48,
    deletions: 19,
    riskScore: 74,
    riskTier: 'High',
    requiresReview: true,
    riskExplanation:
      'Modifies connection acquisition timeout paths inside ConnectionPool.ts under high fan-out load.',
    recommendedTests: [
      'Simulate connection exhaustion and verify release on aborted transactions',
      'Benchmark read-replica failover latency',
    ],
    changedFiles: [
      {
        path: 'src/database/ConnectionPool.ts',
        status: 'modified',
        additions: 15,
        deletions: 7,
        lines: [
          { oldLine: 34, newLine: 34, type: 'context', code: 'export async function borrowConnection(mode: "read" | "write") {' },
          { oldLine: 35, newLine: null, type: 'remove', code: '  return primaryPool.acquire({ timeoutMs: 5000 });' },
          { oldLine: null, newLine: 35, type: 'add', code: '  const target = mode === "read" ? replicaPool : primaryPool;' },
          { oldLine: null, newLine: 36, type: 'add', code: '  return target.acquire({ timeoutMs: 2500, validateOnBorrow: true });' },
          { oldLine: 36, newLine: 37, type: 'context', code: '}' },
        ],
      },
    ],
  },
  {
    id: 'c-9a24d11',
    repoId: 'payment-service',
    shortHash: '9a24d11',
    message: 'fix: resolve null reference in transaction handler',
    fullMessage:
      'fix: resolve null reference in transaction handler when retry metadata is omitted',
    author: 'm.kovacs',
    dateLabel: 'Yesterday, 17:45',
    timestampMs: 1796472900000,
    branch: 'feat/idempotency-retry',
    filesChanged: 3,
    additions: 31,
    deletions: 12,
    riskScore: 58,
    riskTier: 'Medium',
    requiresReview: false,
    riskExplanation:
      'Adds defensive null guards in RetryHandler.ts with paired unit assertions; contained blast radius.',
    recommendedTests: [
      'Confirm undefined retryContext fallback in RetryHandler.spec.ts',
    ],
    changedFiles: [
      {
        path: 'src/utils/RetryHandler.ts',
        status: 'modified',
        additions: 9,
        deletions: 3,
        lines: [
          { oldLine: 21, newLine: 21, type: 'context', code: 'export function resolveRetryDelay(ctx?: RetryContext): number {' },
          { oldLine: 22, newLine: null, type: 'remove', code: '  return ctx.attempt * BASE_DELAY_MS;' },
          { oldLine: null, newLine: 22, type: 'add', code: '  const attempt = ctx?.attempt ?? 1;' },
          { oldLine: null, newLine: 23, type: 'add', code: '  return Math.min(attempt * BASE_DELAY_MS, MAX_DELAY_MS);' },
          { oldLine: 23, newLine: 24, type: 'context', code: '}' },
        ],
      },
    ],
  },
  {
    id: 'c-4c91b0a',
    repoId: 'campus-platform',
    shortHash: '4c91b0a',
    message: 'feat: introduce course enrollment validation',
    fullMessage:
      'feat: introduce course enrollment validation and optimistic waitlist seat lock check',
    author: 's.lin',
    dateLabel: 'Today, 13:20',
    timestampMs: 1796543400000,
    branch: 'develop',
    filesChanged: 8,
    additions: 96,
    deletions: 24,
    riskScore: 68,
    riskTier: 'Medium',
    requiresReview: true,
    riskExplanation:
      'Introduces concurrent seat lock validation across WaitlistReconciler.ts with moderate branching increase.',
    recommendedTests: [
      'Test simultaneous waitlist promotion when final seat opens',
      'Verify prerequisite validation rollback on failed enrollment commit',
    ],
    changedFiles: [
      {
        path: 'src/enrollment/WaitlistReconciler.ts',
        status: 'modified',
        additions: 21,
        deletions: 5,
        lines: [
          { oldLine: 62, newLine: 62, type: 'context', code: 'export async function promoteNextStudent(courseId: string) {' },
          { oldLine: null, newLine: 63, type: 'add', code: '  const seats = await capacityStore.lockAvailable(courseId);' },
          { oldLine: null, newLine: 64, type: 'add', code: '  if (seats <= 0) return { promoted: false };' },
          { oldLine: 63, newLine: 65, type: 'context', code: '  return queueRepo.popEligible(courseId);' },
          { oldLine: 64, newLine: 66, type: 'context', code: '}' },
        ],
      },
    ],
  },
  {
    id: 'c-7f02e88',
    repoId: 'campus-platform',
    shortHash: '7f02e88',
    message: 'fix: prevent overlapping room slot allocation',
    fullMessage:
      'fix: prevent overlapping room slot allocation for cross-listed lab sections',
    author: 'a.patel',
    dateLabel: 'Today, 08:50',
    timestampMs: 1796527200000,
    branch: 'develop',
    filesChanged: 5,
    additions: 44,
    deletions: 16,
    riskScore: 71,
    riskTier: 'High',
    requiresReview: true,
    riskExplanation:
      'Alters interval overlap predicate in RoomAllocator.py which has high downstream timetable coupling.',
    recommendedTests: [
      'Add boundary test for back-to-back lab slots sharing end/start minute',
    ],
    changedFiles: [
      {
        path: 'src/scheduling/RoomAllocator.py',
        status: 'modified',
        additions: 12,
        deletions: 4,
        lines: [
          { oldLine: 41, newLine: 41, type: 'context', code: 'def has_conflict(existing, candidate):' },
          { oldLine: 42, newLine: null, type: 'remove', code: '    return existing.start < candidate.end and candidate.start <= existing.end' },
          { oldLine: null, newLine: 42, type: 'add', code: '    return existing.start < candidate.end and candidate.start < existing.end' },
        ],
      },
    ],
  },
  {
    id: 'c-2d7e31f',
    repoId: 'authentication-api',
    shortHash: '2d7e31f',
    message: 'chore: cache JWKS rotation metadata with jitter backoff',
    fullMessage:
      'chore: cache JWKS rotation metadata with jitter backoff and fallback TTL',
    author: 'k.omar',
    dateLabel: 'Today, 11:05',
    timestampMs: 1796535300000,
    branch: 'main',
    filesChanged: 3,
    additions: 27,
    deletions: 9,
    riskScore: 28,
    riskTier: 'Low',
    requiresReview: false,
    riskExplanation:
      'Low-risk caching adjustment in KeyRotationCache.ts with strong historical stability and unit test parity.',
    recommendedTests: [
      'Confirm TTL expiry refresh test passes in KeyRotationCache.spec.ts',
    ],
    changedFiles: [
      {
        path: 'src/jwks/KeyRotationCache.ts',
        status: 'modified',
        additions: 11,
        deletions: 4,
        lines: [
          { oldLine: 19, newLine: 19, type: 'context', code: 'export function getCacheExpiryMs(baseTtlMs: number): number {' },
          { oldLine: 20, newLine: null, type: 'remove', code: '  return Date.now() + baseTtlMs;' },
          { oldLine: null, newLine: 20, type: 'add', code: '  const jitterMs = Math.floor(baseTtlMs * 0.1 * Math.random());' },
          { oldLine: null, newLine: 21, type: 'add', code: '  return Date.now() + baseTtlMs + jitterMs;' },
          { oldLine: 21, newLine: 22, type: 'context', code: '}' },
        ],
      },
    ],
  },
  {
    id: 'c-5e18a04',
    repoId: 'authentication-api',
    shortHash: '5e18a04',
    message: 'test: add PKCE verifier length regression specs',
    fullMessage:
      'test: add PKCE verifier length regression specs for 43–128 char bounds',
    author: 'k.omar',
    dateLabel: 'Yesterday, 15:20',
    timestampMs: 1796464200000,
    branch: 'fix/pkce-verifier',
    filesChanged: 2,
    additions: 52,
    deletions: 4,
    riskScore: 19,
    riskTier: 'Low',
    requiresReview: false,
    riskExplanation:
      'Test-only coverage expansion around PkceCallbackHandler.go with zero production blast radius.',
    recommendedTests: [
      'Verify CI Go test suite passes across boundary cases',
    ],
    changedFiles: [
      {
        path: 'src/oauth/PkceCallbackHandler.go',
        status: 'modified',
        additions: 8,
        deletions: 2,
        lines: [
          { oldLine: 55, newLine: 55, type: 'context', code: 'func ValidateVerifier(v string) bool {' },
          { oldLine: 56, newLine: null, type: 'remove', code: '  return len(v) >= 43' },
          { oldLine: null, newLine: 56, type: 'add', code: '  return len(v) >= 43 && len(v) <= 128' },
          { oldLine: 57, newLine: 57, type: 'context', code: '}' },
        ],
      },
    ],
  },
];
