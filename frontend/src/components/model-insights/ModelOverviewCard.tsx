import { BookOpen, ChevronDown, Cpu, HelpCircle, Info } from 'lucide-react';
import { useState } from 'react';
import type { HealthResponse, MetricsOverviewResponse } from '../../types/api';

type TermKey =
  | 'random_forest'
  | 'model_version'
  | 'features'
  | 'decision_threshold'
  | 'probability_calibration'
  | 'production_model';

interface TechnicalTermDefinition {
  key: TermKey;
  label: string;
  shortTooltip: string;
  definition: string;
}

const TECHNICAL_TERMS: TechnicalTermDefinition[] = [
  {
    key: 'random_forest',
    label: 'Random Forest',
    shortTooltip: 'Ensemble algorithm combining many decision trees.',
    definition:
      'Random Forest combines predictions from multiple decision trees trained on historical commit samples to reduce single-tree variance.',
  },
  {
    key: 'model_version',
    label: 'Model version',
    shortTooltip: 'Saved release tag for this trained pipeline.',
    definition:
      'The model version identifies the exact saved artifact bundle and configuration release (for example v0.1.0) so every prediction remains reproducible and auditable.',
  },
  {
    key: 'features',
    label: 'Features',
    shortTooltip: 'Measurable signals extracted from each commit.',
    definition:
      'Features are measurable characteristics of a software change—such as lines modified, file history, author activity, and AST complexity—that the model uses to make a prediction.',
  },
  {
    key: 'decision_threshold',
    label: 'Decision threshold',
    shortTooltip: 'Score cutoff separating normal vs elevated risk.',
    definition:
      'The threshold is the configured cutoff used to convert a model score into a classification. Commits scoring at or above this cutoff are flagged for elevated defect risk.',
  },
  {
    key: 'probability_calibration',
    label: 'Probability calibration',
    shortTooltip: 'Whether raw scores reflect true empirical likelihoods.',
    definition:
      'Calibration describes how closely predicted probabilities correspond to observed outcome frequencies. Uncalibrated tree-vote scores rank relative risk well without claiming exact real-world odds.',
  },
  {
    key: 'production_model',
    label: 'Production model',
    shortTooltip: 'Default validated baseline commit-risk pipeline.',
    definition:
      'The production model is the frozen, verified baseline pipeline currently serving standard commit-level risk predictions (kept isolated from experimental models).',
  },
];

const WORKFLOW_STEPS: Array<{ step: string; title: string; detail: string }> = [
  {
    step: '01',
    title: 'A developer submits or selects a repository.',
    detail:
      'You choose an indexed repository workspace or onboard a public Git repository by HTTPS URL.',
  },
  {
    step: '02',
    title: 'The application analyzes software commits.',
    detail:
      'Commit diffs, touched files, parent revisions, and strictly prior historical context are inspected without using future commits.',
  },
  {
    step: '03',
    title: 'Relevant code-change features are extracted.',
    detail:
      'Churn, developer history, file hotspot counts, and structural complexity metrics are compiled into the schema expected by the model.',
  },
  {
    step: '04',
    title: 'The trained ML model analyzes those features.',
    detail:
      'The frozen preprocessing pipeline and selected classifier evaluate the commit-level feature vector deterministically.',
  },
  {
    step: '05',
    title: 'The model produces a risk score.',
    detail:
      'For Random Forest, decision trees cast weighted votes that aggregate into a continuous commit-level risk score between 0 and 1.',
  },
  {
    step: '06',
    title: 'The score is evaluated against the configured decision threshold.',
    detail:
      'Scores meeting or exceeding the frozen cutoff trigger an elevated defect-risk flag alongside SHAP feature attributions.',
  },
];

function formatTrainingDate(rawUtc: string | null | undefined): string {
  if (!rawUtc || !rawUtc.trim()) return 'Unavailable';
  const parsed = Date.parse(rawUtc);
  if (Number.isNaN(parsed)) return rawUtc.trim().slice(0, 10) || 'Unavailable';
  return `${new Date(parsed).toISOString().slice(0, 10)} UTC`;
}

function formatMetricNum(value: number | null | undefined, digits = 3): string {
  if (typeof value !== 'number' || Number.isNaN(value)) return 'Unavailable';
  return value.toFixed(digits);
}

function deriveAlgorithmDescription(
  selectedName: string | undefined,
  displayName: string | undefined,
): { label: string; isRandomForest: boolean; summary: string } {
  const combined = `${selectedName ?? ''} ${displayName ?? ''}`.toLowerCase();
  const isRandomForest = combined.includes('random_forest') || combined.includes('random forest');
  if (isRandomForest) {
    return {
      label: 'Random Forest (Decision Tree Ensemble)',
      isRandomForest: true,
      summary:
        'Random Forest combines predictions from multiple decision trees to make a final prediction.',
    };
  }
  const cleanLabel = displayName?.trim() || selectedName?.trim() || 'Unavailable';
  return {
    label: cleanLabel,
    isRandomForest: false,
    summary:
      cleanLabel === 'Unavailable'
        ? 'Algorithm metadata was not provided by the backend response.'
        : `${cleanLabel} evaluates structured commit features to estimate defect risk.`,
  };
}

export interface ModelOverviewCardProps {
  metrics: MetricsOverviewResponse;
  health?: HealthResponse | null;
}

export function ModelOverviewCard({ metrics, health = null }: ModelOverviewCardProps) {
  const [howItWorksOpen, setHowItWorksOpen] = useState(false);
  const [glossaryOpen, setGlossaryOpen] = useState(false);
  const [activeTerm, setActiveTerm] = useState<TermKey | null>(null);

  const selectedEntry = metrics.models.find((m) => m.name === metrics.selected_model_name);
  const algorithmInfo = deriveAlgorithmDescription(
    metrics.selected_model_name,
    metrics.selected_model_display_name,
  );

  const modelDisplayName =
    metrics.selected_model_display_name?.trim() ||
    metrics.selected_model_name?.trim() ||
    'Unavailable';
  const modelKey = metrics.selected_model_name?.trim();
  const modelVersion = metrics.model_version?.trim()
    ? `v${metrics.model_version.trim().replace(/^v/i, '')}`
    : 'Unavailable';
  const trainingDate = formatTrainingDate(metrics.trained_at_utc);
  const featureCountLabel =
    typeof metrics.feature_count === 'number' &&
    Number.isFinite(metrics.feature_count) &&
    metrics.feature_count > 0
      ? `${metrics.feature_count} features`
      : 'Unavailable';
  const thresholdLabel =
    typeof metrics.selected_threshold === 'number' &&
    Number.isFinite(metrics.selected_threshold)
      ? metrics.selected_threshold.toFixed(2)
      : 'Unavailable';
  const calibrationLabel =
    metrics.probability_calibrated === true
      ? 'Calibrated probabilities'
      : 'Uncalibrated (tree-vote scores)';

  let modelStatusLabel = 'Metadata Ready';
  let statusPositive = true;
  if (health && health.model_loaded === false) {
    modelStatusLabel = 'Degraded · Not Loaded';
    statusPositive = false;
  } else if (health?.model_loaded === true) {
    modelStatusLabel = selectedEntry?.status
      ? `Active · ${selectedEntry.status} (Loaded)`
      : 'Active · Loaded';
  } else if (selectedEntry?.status?.trim()) {
    modelStatusLabel = `Active · ${selectedEntry.status.trim()}`;
  } else if (!modelKey && !metrics.selected_model_display_name?.trim()) {
    modelStatusLabel = 'Metadata Incomplete';
    statusPositive = false;
  }

  const focusTerm = (key: TermKey) => {
    setGlossaryOpen(true);
    setActiveTerm(key);
  };

  const metadataFields: Array<{
    label: string;
    value: string;
    subtext?: string;
    termKey?: TermKey;
  }> = [
    {
      label: 'Model Name',
      value: modelDisplayName,
      subtext:
        modelKey && modelKey !== modelDisplayName
          ? `Identifier: ${modelKey}`
          : 'Production commit classifier',
      termKey: 'production_model',
    },
    {
      label: 'Algorithm',
      value: algorithmInfo.label,
      subtext: algorithmInfo.isRandomForest
        ? 'Class-weighted tree ensemble'
        : 'Supervised binary risk classifier',
      termKey: 'random_forest',
    },
    {
      label: 'Model Version',
      value: modelVersion,
      subtext: `Corpus: ${metrics.repository_id?.trim() || 'Unavailable'}`,
      termKey: 'model_version',
    },
    {
      label: 'Model Status',
      value: modelStatusLabel,
      subtext: statusPositive
        ? 'Serving commit-level inference'
        : 'Verify backend model artifacts',
    },
    {
      label: 'Training Date',
      value: trainingDate,
      subtext: 'Chronological split checkpoint',
    },
    {
      label: 'Number of Features',
      value: featureCountLabel,
      subtext: 'Commit & code-change attributes',
      termKey: 'features',
    },
    {
      label: 'Decision Threshold',
      value: thresholdLabel,
      subtext:
        thresholdLabel === 'Unavailable'
          ? 'Cutoff not reported'
          : `Scores ≥ ${thresholdLabel} flag elevated risk`,
      termKey: 'decision_threshold',
    },
    {
      label: 'Calibration Status',
      value: calibrationLabel,
      subtext: metrics.probability_calibrated
        ? 'Post-hoc calibrated output'
        : 'Relative risk ranking, not calibrated odds',
      termKey: 'probability_calibration',
    },
  ];

  return (
    <section
      aria-labelledby="active-model-heading"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-7"
    >
      {/* Top Plain-Language Introduction */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] pb-5 lg:flex-row lg:items-start">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <Cpu className="h-3.5 w-3.5" />
            <span>Active Production Architecture</span>
          </span>
          <h2
            id="active-model-heading"
            className="mt-2 font-[var(--font-serif)] text-3xl text-[#191A17]"
          >
            Your Active Model
          </h2>
          <p className="mt-3 text-[15px] leading-relaxed text-[#191A17]">
            CodeChange Intelligence uses a machine learning model to analyze software commit
            characteristics and estimate the likelihood of bug-related changes.
          </p>
          <p className="mt-2 text-[14px] leading-relaxed text-[#5C5B55]">
            {algorithmInfo.summary}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 lg:justify-end">
          <span
            className={`border px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] uppercase ${
              statusPositive
                ? 'border-[#72947B]/50 bg-[#72947B]/12 text-[#4B6B54]'
                : 'border-[#D99442]/50 bg-[#D99442]/12 text-[#9A631A]'
            }`}
          >
            {modelStatusLabel}
          </span>
          {modelKey && (
            <span className="border border-[#D8D4C8] bg-[#EAE7DC]/70 px-3 py-1.5 font-[var(--font-mono-code)] text-[11px] text-[#5C5B55]">
              {modelKey}
            </span>
          )}
        </div>
      </div>

      {/* Commit-Level Prediction Scope Notice */}
      <div
        role="note"
        className="flex items-start gap-3 border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-3 text-[13.5px] text-[#191A17]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
        <p>
          <strong>Commit-Level Scope:</strong> The production model generates commit-level
          predictions evaluating an entire software change set—not individual file-level
          predictions. Separate file-level indicators are shown in the File Risk Explorer.
        </p>
      </div>

      {/* Obsidian Metadata Specification Sheet */}
      <div className="obsidian-grid-bg border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-3.5">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Model Metadata &amp; Operating Configuration
          </span>
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
            Source: GET /api/v1/metrics
          </span>
        </div>

        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {metadataFields.map((field) => {
            const linkedTerm = field.termKey
              ? TECHNICAL_TERMS.find((t) => t.key === field.termKey)
              : undefined;
            return (
              <div
                key={field.label}
                className="flex flex-col justify-between border border-[#31322C] bg-[#232420] p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#A8A69E] uppercase">
                    {field.label}
                  </dt>
                  {linkedTerm && (
                    <button
                      type="button"
                      onClick={() => focusTerm(linkedTerm.key)}
                      title={linkedTerm.shortTooltip}
                      aria-label={`Explain ${field.label}: ${linkedTerm.shortTooltip}`}
                      className="inline-flex h-5 w-5 shrink-0 cursor-pointer items-center justify-center rounded-full border border-[#31322C] text-[#A8A69E] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
                    >
                      <HelpCircle className="h-3 w-3" />
                    </button>
                  )}
                </div>
                <dd className="mt-2 font-[var(--font-serif)] text-xl leading-snug text-[#F3F1E8]">
                  {field.value}
                </dd>
                {field.subtext && (
                  <p className="mt-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
                    {field.subtext}
                  </p>
                )}
              </div>
            );
          })}
        </dl>

        {/* Technical Evaluation Snapshot (retained for transparency) */}
        <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-[#31322C] pt-4 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-4">
          <div className="border border-[#31322C] bg-[#232420]/70 px-3 py-2.5">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Validation PR-AUC</dt>
            <dd className="mt-1 text-base text-[#F3F1E8]">
              {formatMetricNum(selectedEntry?.validation_metrics?.pr_auc)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#232420]/70 px-3 py-2.5">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Test ROC-AUC</dt>
            <dd className="mt-1 text-base text-[#F3F1E8]">
              {formatMetricNum(selectedEntry?.test_metrics?.roc_auc)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#232420]/70 px-3 py-2.5">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Test PR-AUC</dt>
            <dd className="mt-1 text-base text-[#F3F1E8]">
              {formatMetricNum(selectedEntry?.test_metrics?.pr_auc)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#232420]/70 px-3 py-2.5">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Training Corpus</dt>
            <dd className="mt-1 text-base text-[#F3F1E8]">
              {metrics.repository_id?.trim() || 'Unavailable'}
            </dd>
          </div>
        </dl>
      </div>

      {/* Expandable Sections: "How does it work?" & Technical Terms Glossary */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* How does it work? */}
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45">
          <button
            type="button"
            onClick={() => setHowItWorksOpen((open) => !open)}
            aria-expanded={howItWorksOpen}
            aria-controls="how-does-it-work-panel"
            className="flex w-full cursor-pointer items-center justify-between gap-3 px-4 py-3.5 text-left transition-colors hover:bg-[#EAE7DC]/75"
          >
            <span className="inline-flex items-center gap-2.5">
              <BookOpen className="h-4 w-4 text-[#C65E3D]" />
              <span className="font-[var(--font-serif)] text-lg text-[#191A17]">
                How does it work?
              </span>
            </span>
            <ChevronDown
              className={`h-4 w-4 shrink-0 text-[#5C5B55] transition-transform ${
                howItWorksOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {howItWorksOpen && (
            <div
              id="how-does-it-work-panel"
              className="space-y-3 border-t border-[#D8D4C8] bg-[#F3F1E8] p-4"
            >
              <ol className="space-y-2.5">
                {WORKFLOW_STEPS.map((item) => (
                  <li
                    key={item.step}
                    className="flex items-start gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3"
                  >
                    <span className="font-[var(--font-mono-label)] text-[11px] font-semibold text-[#C65E3D]">
                      {item.step}
                    </span>
                    <div>
                      <p className="text-[13.5px] font-medium text-[#191A17]">{item.title}</p>
                      <p className="mt-0.5 text-[12.5px] leading-relaxed text-[#5C5B55]">
                        {item.detail}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
              <p className="border-t border-[#D8D4C8] pt-3 text-[12.5px] leading-relaxed text-[#5C5B55]">
                Remember: this pipeline predicts defect risk for an{' '}
                <strong className="text-[#191A17]">entire commit</strong> using strictly prior
                repository history—not isolated file-level probabilities.
              </p>
            </div>
          )}
        </div>

        {/* Technical Terms Explained */}
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45">
          <button
            type="button"
            onClick={() => setGlossaryOpen((open) => !open)}
            aria-expanded={glossaryOpen}
            aria-controls="technical-terms-panel"
            className="flex w-full cursor-pointer items-center justify-between gap-3 px-4 py-3.5 text-left transition-colors hover:bg-[#EAE7DC]/75"
          >
            <span className="inline-flex items-center gap-2.5">
              <HelpCircle className="h-4 w-4 text-[#C65E3D]" />
              <span className="font-[var(--font-serif)] text-lg text-[#191A17]">
                Technical Terms Explained
              </span>
            </span>
            <ChevronDown
              className={`h-4 w-4 shrink-0 text-[#5C5B55] transition-transform ${
                glossaryOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {/* Compact interactive chips always available even when accordion is collapsed */}
          <div className="flex flex-wrap gap-1.5 border-t border-[#D8D4C8] px-4 py-3">
            {TECHNICAL_TERMS.map((term) => {
              const isSelected = glossaryOpen && activeTerm === term.key;
              return (
                <button
                  key={term.key}
                  type="button"
                  title={term.shortTooltip}
                  onClick={() => {
                    if (isSelected) {
                      setActiveTerm(null);
                    } else {
                      focusTerm(term.key);
                    }
                  }}
                  aria-pressed={isSelected}
                  className={`cursor-pointer rounded-[2px] border px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] transition-colors ${
                    isSelected
                      ? 'border-[#C65E3D] bg-[#C65E3D] text-[#F3F1E8]'
                      : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17] hover:border-[#C65E3D]'
                  }`}
                >
                  {term.label}
                </button>
              );
            })}
          </div>

          {glossaryOpen && (
            <div
              id="technical-terms-panel"
              role="region"
              aria-label="Technical term definitions"
              className="space-y-2.5 border-t border-[#D8D4C8] bg-[#F3F1E8] p-4"
            >
              {TECHNICAL_TERMS.map((term) => {
                const isHighlighted = activeTerm === term.key;
                return (
                  <div
                    key={term.key}
                    className={`border p-3 transition-colors ${
                      isHighlighted
                        ? 'border-[#C65E3D] bg-[#C65E3D]/8'
                        : 'border-[#D8D4C8] bg-[#EAE7DC]/30'
                    }`}
                  >
                    <p className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#191A17] uppercase">
                      {term.label}
                    </p>
                    <p className="mt-1 text-[13px] leading-relaxed text-[#5C5B55]">
                      {term.definition}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
