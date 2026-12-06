export interface ModelOverviewInfo {
  modelName: string;
  modelFamily: string;
  version: string;
  datasetSize: string;
  featureCount: number;
  lastTrainingDate: string;
  status: string;
}

export interface EvaluationMetricCard {
  id: string;
  label: string;
  value: string;
  explanation: string;
}

export interface GlobalFeatureRank {
  rank: number;
  feature: string;
  importance: number;
  explanation: string;
}

export interface ShapContributionItem {
  feature: string;
  contribution: number;
  why: string;
  realWorldExample: string;
}

export interface LocalShapCase {
  commitHash: string;
  repoId: string;
  message: string;
  baseScore: number;
  finalScore: number;
  contributions: ShapContributionItem[];
}

export const MODEL_OVERVIEW_INFO: ModelOverviewInfo = {
  modelName: 'CodeChange Risk Classifier',
  modelFamily: 'Gradient Boosting / XGBoost (illustrative configuration)',
  version: 'v0.4-blueprint (Demo)',
  datasetSize: '18,420 commits (illustrative benchmark)',
  featureCount: 24,
  lastTrainingDate: 'Planned · Not yet trained',
  status: 'Demo / Not connected',
};

export const ILLUSTRATIVE_EVAL_METRICS: EvaluationMetricCard[] = [
  {
    id: 'accuracy',
    label: 'Accuracy',
    value: '0.84',
    explanation: 'Share of illustrative commits correctly classified across defect vs. clean labels.',
  },
  {
    id: 'precision',
    label: 'Precision',
    value: '0.79',
    explanation: 'Proportion of flagged high-risk commits that correspond to defect-inducing changes.',
  },
  {
    id: 'recall',
    label: 'Recall',
    value: '0.82',
    explanation: 'Proportion of historical defect-inducing commits successfully surfaced before merge.',
  },
  {
    id: 'f1',
    label: 'F1 Score',
    value: '0.80',
    explanation: 'Harmonic balance between precision and recall under class-imbalanced commit logs.',
  },
  {
    id: 'roc-auc',
    label: 'ROC-AUC',
    value: '0.88',
    explanation: 'Ranking separation between defect-prone and clean commits across decision thresholds.',
  },
];

export const ILLUSTRATIVE_CONFUSION_MATRIX = {
  truePositive: 312,
  falsePositive: 83,
  falseNegative: 68,
  trueNegative: 1137,
};

export const ILLUSTRATIVE_ROC_CURVE: Array<{ fpr: number; tpr: number }> = [
  { fpr: 0, tpr: 0 },
  { fpr: 0.05, tpr: 0.34 },
  { fpr: 0.12, tpr: 0.58 },
  { fpr: 0.22, tpr: 0.76 },
  { fpr: 0.36, tpr: 0.87 },
  { fpr: 0.55, tpr: 0.94 },
  { fpr: 0.78, tpr: 0.98 },
  { fpr: 1, tpr: 1 },
];

export const ILLUSTRATIVE_PR_CURVE: Array<{ recall: number; precision: number }> = [
  { recall: 0.05, precision: 0.94 },
  { recall: 0.25, precision: 0.9 },
  { recall: 0.45, precision: 0.86 },
  { recall: 0.65, precision: 0.83 },
  { recall: 0.82, precision: 0.79 },
  { recall: 0.92, precision: 0.66 },
  { recall: 1, precision: 0.42 },
];

export const GLOBAL_FEATURE_IMPORTANCE: GlobalFeatureRank[] = [
  {
    rank: 1,
    feature: 'Code churn',
    importance: 0.24,
    explanation: 'Total lines added and deleted over recent sliding commit windows.',
  },
  {
    rank: 2,
    feature: 'Previous bug history',
    importance: 0.19,
    explanation: 'Frequency of historical bug-fix commits touching the same files.',
  },
  {
    rank: 3,
    feature: 'Dependency centrality',
    importance: 0.15,
    explanation: 'How many downstream modules import or invoke the modified unit.',
  },
  {
    rank: 4,
    feature: 'File complexity',
    importance: 0.13,
    explanation: 'Cyclomatic branching depth and conditional nesting delta.',
  },
  {
    rank: 5,
    feature: 'Change frequency',
    importance: 0.11,
    explanation: 'Number of distinct commits modifying the module in the last 30 days.',
  },
  {
    rank: 6,
    feature: 'Number of modified files',
    importance: 0.08,
    explanation: 'Breadth of a commit across independent directories and packages.',
  },
  {
    rank: 7,
    feature: 'Commit size',
    importance: 0.06,
    explanation: 'Raw patch volume across all changed hunks in the commit.',
  },
  {
    rank: 8,
    feature: 'Developer experience',
    importance: 0.04,
    explanation: 'Author familiarity and prior ownership ratio within the touched module.',
  },
];

export const TRAINING_SUMMARY_ITEMS = [
  {
    label: 'Planned Dataset Scope',
    value: 'Time-ordered open-source & service Git histories (illustrative 18,420 commits)',
  },
  {
    label: 'Validation Split',
    value: 'Chronological 80% train / 20% holdout to prevent temporal leakage',
  },
  {
    label: 'Training Status',
    value: 'Blueprint only — no model weights trained or loaded in Phase 6',
  },
  {
    label: 'Evaluation Snapshot',
    value: 'Illustrative UI benchmark values for design validation',
  },
];

export const SHAP_LOCAL_EXPLANATIONS: LocalShapCase[] = [
  {
    commitHash: '8f4a92c',
    repoId: 'payment-service',
    message: 'refactor: update payment processing flow',
    baseScore: 42,
    finalScore: 78,
    contributions: [
      {
        feature: 'Code churn (30d)',
        contribution: 16,
        why: 'Files with rapid consecutive edits often accumulate conflicting assumptions across patches.',
        realWorldExample: 'PaymentService.ts was edited 19 times across 3 release cycles.',
      },
      {
        feature: 'Dependency centrality',
        contribution: 13,
        why: 'Changes inside heavily imported services expose multiple downstream callers at once.',
        realWorldExample: 'CheckoutController and fallback workers both rely on captureCharge().',
      },
      {
        feature: 'File complexity delta',
        contribution: 11,
        why: 'Added conditional branches around retry bypass flags create untested execution paths.',
        realWorldExample: 'New lockRegistry.acquire() guard introduced nested fallback branching.',
      },
      {
        feature: 'Number of modified files',
        contribution: 5,
        why: 'Cross-layer commits touching controller + service simultaneously require broader coordination.',
        realWorldExample: '12 files modified across API and settlement layers.',
      },
      {
        feature: 'Developer experience',
        contribution: -9,
        why: 'High prior author ownership in a module typically reduces misinterpretation risk.',
        realWorldExample: 'Author e.vasquez authored 82% of historical baseline commits in this module.',
      },
    ],
  },
  {
    commitHash: '6b12d9e',
    repoId: 'payment-service',
    message: 'fix: handle expired authentication tokens',
    baseScore: 42,
    finalScore: 86,
    contributions: [
      {
        feature: 'Previous bug history',
        contribution: 21,
        why: 'Subsystems with repeated hotfixes tend to harbor subtle edge-case regressions.',
        realWorldExample: 'TokenValidator.ts required 3 prior boundary fixes in the past 45 days.',
      },
      {
        feature: 'Dependency centrality',
        contribution: 15,
        why: 'Authentication validators sit in front of 11 protected endpoints.',
        realWorldExample: 'Every authenticated checkout route invokes verifyTokenWindow().',
      },
      {
        feature: 'File complexity delta',
        contribution: 12,
        why: 'Clock-skew drift arithmetic introduces boundary off-by-one sensitivity.',
        realWorldExample: 'Changed <= boundary check on claims.exp * 1000 + MAX_SKEW_MS.',
      },
      {
        feature: 'Developer experience',
        contribution: -4,
        why: 'Familiarity with token verification invariants offsets part of the structural risk.',
        realWorldExample: 'Maintainer m.kovacs previously authored session revocation guards.',
      },
    ],
  },
  {
    commitHash: '4c91b0a',
    repoId: 'campus-platform',
    message: 'feat: introduce course enrollment validation',
    baseScore: 42,
    finalScore: 68,
    contributions: [
      {
        feature: 'File complexity delta',
        contribution: 14,
        why: 'Concurrency lock checks add state-transition branches that are hard to cover without race tests.',
        realWorldExample: 'Added optimistic capacityStore.lockAvailable() early return.',
      },
      {
        feature: 'Change frequency',
        contribution: 10,
        why: 'Frequent edits prior to registration periods increase integration drift.',
        realWorldExample: 'WaitlistReconciler.ts changed 13 times in the past 30 days.',
      },
      {
        feature: 'Commit size',
        contribution: 7,
        why: 'Larger feature additions carry more surface area for subtle edge cases.',
        realWorldExample: '96 lines added across 8 enrollment files.',
      },
      {
        feature: 'Developer experience',
        contribution: -5,
        why: 'Domain owner familiarity lowers misconfiguration likelihood.',
        realWorldExample: 'Author s.lin maintains the enrollment module baseline.',
      },
    ],
  },
  {
    commitHash: '2d7e31f',
    repoId: 'authentication-api',
    message: 'chore: cache JWKS rotation metadata with jitter backoff',
    baseScore: 42,
    finalScore: 28,
    contributions: [
      {
        feature: 'Previous bug history',
        contribution: -9,
        why: 'Modules with zero historical defect fixes over 90 days show strong baseline stability.',
        realWorldExample: 'KeyRotationCache.ts has 0 bug-fix commits in the past quarter.',
      },
      {
        feature: 'Commit size',
        contribution: -6,
        why: 'Small, self-contained edits are straightforward to review and verify.',
        realWorldExample: 'Only 27 lines added across 3 files.',
      },
      {
        feature: 'Developer experience',
        contribution: -5,
        why: 'Primary maintainer familiarity reduces subtle API misuse.',
        realWorldExample: 'Author k.omar owns 90% of JWKS rotation code.',
      },
      {
        feature: 'File complexity delta',
        contribution: 6,
        why: 'Random jitter introduces minor non-determinism in cache expiry tests.',
        realWorldExample: 'Added Math.random() jitter calculation inside getCacheExpiryMs().',
      },
    ],
  },
];
