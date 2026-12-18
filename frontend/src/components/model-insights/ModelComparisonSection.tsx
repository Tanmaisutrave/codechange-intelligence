import { AlertTriangle, GitCompare, Info } from 'lucide-react';
import { useState } from 'react';
import type {
  CrossRepoEvaluationResponse,
  MetricsOverviewResponse,
} from '../../types/api';
import { EmptyState } from '../app/EmptyState';

type ComparisonSplit = 'test' | 'validation';

function formatNum(v: number | null | undefined, digits = 3): string {
  if (typeof v !== 'number' || Number.isNaN(v)) return '—';
  return v.toFixed(digits);
}

function inferAlgorithmLabel(name: string, displayName: string): string {
  const combined = `${name} ${displayName}`.toLowerCase();
  if (combined.includes('random_forest') || combined.includes('random forest')) {
    return 'Random Forest Ensemble';
  }
  if (combined.includes('xgboost')) {
    return 'Gradient Boosted Trees (XGBoost)';
  }
  if (combined.includes('logistic')) {
    return 'Logistic Regression (Linear)';
  }
  return displayName || name || 'Unavailable';
}

export interface ModelComparisonSectionProps {
  metrics: MetricsOverviewResponse;
  crossRepoData?: CrossRepoEvaluationResponse | null;
}

export function ModelComparisonSection({
  metrics,
  crossRepoData = null,
}: ModelComparisonSectionProps) {
  const [splitView, setSplitView] = useState<ComparisonSplit>('test');

  const splitStats = metrics.splits[splitView];
  const datasetSummary = splitStats
    ? `${metrics.repository_id} · ${splitView === 'test' ? 'Held-Out Test' : 'Validation'} (${splitStats.count.toLocaleString()} commits)`
    : `${metrics.repository_id} · ${splitView === 'test' ? 'Held-Out Test' : 'Validation'}`;

  const comparableModels = metrics.models.filter(
    (m) => m.status === 'trained' && (m.test_metrics || m.validation_metrics),
  );
  const nonComparableBaselineEntries = metrics.models.filter(
    (m) => m.status !== 'trained' || (!m.test_metrics && !m.validation_metrics),
  );

  const experimentalModels = crossRepoData?.experimental_registry?.models ?? [];

  return (
    <section
      aria-labelledby="compare-models-heading"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-7"
    >
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] pb-4 lg:flex-row lg:items-end">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <GitCompare className="h-3.5 w-3.5" />
            <span>Candidate Benchmark &amp; Production Selection</span>
          </span>
          <h2
            id="compare-models-heading"
            className="mt-1.5 font-[var(--font-serif)] text-3xl text-[#191A17]"
          >
            Compare Machine Learning Models
          </h2>
          <p className="mt-2 max-w-3xl text-[14px] leading-relaxed text-[#5C5B55]">
            Side-by-side metrics across candidate models trained and evaluated on the identical{' '}
            <span className="font-[var(--font-mono-code)] text-[#191A17]">
              {metrics.repository_id}
            </span>{' '}
            chronological cohort. Production selection was locked using validation performance
            before held-out test inspection.
          </p>
        </div>

        <div
          role="group"
          aria-label="Comparison evaluation split"
          className="inline-flex shrink-0 border border-[#D8D4C8] bg-[#EAE7DC]/60 p-1"
        >
          <button
            type="button"
            onClick={() => setSplitView('test')}
            aria-pressed={splitView === 'test'}
            className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
              splitView === 'test'
                ? 'bg-[#1B1C19] text-[#F3F1E8]'
                : 'text-[#5C5B55] hover:text-[#191A17]'
            }`}
          >
            Held-Out Test Set
          </button>
          <button
            type="button"
            onClick={() => setSplitView('validation')}
            aria-pressed={splitView === 'validation'}
            className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
              splitView === 'validation'
                ? 'bg-[#1B1C19] text-[#F3F1E8]'
                : 'text-[#5C5B55] hover:text-[#191A17]'
            }`}
          >
            Validation Set
          </button>
        </div>
      </div>

      {metrics.models.length === 0 || comparableModels.length === 0 ? (
        <EmptyState
          icon={GitCompare}
          eyebrow="Comparison Unavailable"
          title="No comparable model evaluation results are available"
          description="Comparable candidate evaluations evaluated on the same dataset and split cohort could not be loaded from the backend."
          statusLabel="Unavailable"
          plannedCapabilities={[
            'Compares candidate classifiers evaluated on identical chronological splits.',
          ]}
        />
      ) : (
        <>
          <div
            role="note"
            className="flex items-start gap-2.5 border border-[#D8D4C8] bg-[#EAE7DC]/55 px-4 py-3 text-[12.5px] text-[#5C5B55]"
          >
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
            <p>
              Each candidate below used its validation-selected operating threshold (for example
              0.65, 0.70, or 0.90). Only candidates evaluated on the same chronological{' '}
              <span className="font-[var(--font-mono-code)] text-[#191A17]">
                {metrics.repository_id}
              </span>{' '}
              split are compared directly in this table; experimental models are never promoted
              automatically.
            </p>
          </div>

          <div className="overflow-x-auto border border-[#D8D4C8]">
            <table className="w-full min-w-[920px] border-collapse text-left text-[13px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/60 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#5C5B55] uppercase">
                  <th className="px-3.5 py-3">Model Name</th>
                  <th className="px-3 py-3">Model Version</th>
                  <th className="px-3 py-3">Algorithm</th>
                  <th className="px-3 py-3">ROC-AUC</th>
                  <th className="px-3 py-3">PR-AUC</th>
                  <th className="px-3 py-3">Precision</th>
                  <th className="px-3 py-3">Recall</th>
                  <th className="px-3 py-3">F1-Score</th>
                  <th className="px-3 py-3">Evaluation Dataset</th>
                  <th className="px-3.5 py-3">Model Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8] bg-[#F3F1E8]">
                {comparableModels.map((m) => {
                  const isActiveProd = m.name === metrics.selected_model_name;
                  const snap = splitView === 'test' ? m.test_metrics : m.validation_metrics;
                  const cm =
                    splitView === 'test'
                      ? metrics.confusion_matrices[m.name]?.test
                      : metrics.confusion_matrices[m.name]?.validation;

                  return (
                    <tr
                      key={m.name}
                      className={isActiveProd ? 'bg-[#C65E3D]/6' : 'hover:bg-[#EAE7DC]/35'}
                    >
                      <td className="px-3.5 py-3 font-medium text-[#191A17]">
                        <span className="block">{m.display_name}</span>
                        <span className="font-[var(--font-mono-code)] text-[10.5px] text-[#77766F]">
                          {m.name} · cutoff {m.frozen_threshold ?? '—'}
                        </span>
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] text-[12px] text-[#191A17]">
                        {isActiveProd
                          ? `v${metrics.model_version || '0.1.0'}`
                          : 'Baseline cohort'}
                      </td>
                      <td className="px-3 py-3 text-[12.5px] text-[#5C5B55]">
                        {inferAlgorithmLabel(m.name, m.display_name)}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] text-[#191A17]">
                        {formatNum(snap?.roc_auc)}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] font-medium text-[#191A17]">
                        {formatNum(snap?.pr_auc)}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] text-[#191A17]">
                        {formatNum(snap?.precision)}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] text-[#191A17]">
                        {formatNum(snap?.recall)}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-code)] text-[#191A17]">
                        {formatNum(snap?.f1_score)}
                        {cm && (
                          <span className="block text-[10px] text-[#77766F]">
                            {cm.tp} TP / {cm.fp} FP
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#5C5B55]">
                        {snap ? datasetSummary : 'Split metrics unavailable'}
                      </td>
                      <td className="px-3.5 py-3">
                        {isActiveProd ? (
                          <span className="inline-block border border-[#72947B]/50 bg-[#72947B]/15 px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] font-medium text-[#4B6B54] uppercase">
                            Active Production
                          </span>
                        ) : (
                          <span className="inline-block border border-[#D8D4C8] bg-[#EAE7DC]/70 px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#5C5B55] uppercase">
                            Candidate · {m.status}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Non-Comparable / Different-Dataset Models Disclosure */}
      {(nonComparableBaselineEntries.length > 0 || experimentalModels.length > 0) && (
        <div
          role="region"
          aria-label="Incompatible or non-comparable models notice"
          className="border border-[#D99442]/50 bg-[#D99442]/10 p-4"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#9A631A]" />
            <div className="space-y-2 text-[12.5px] text-[#191A17]">
              <p className="font-medium">
                Non-Comparable or Experimental Models Evaluated Separately (Never Auto-Promoted)
              </p>
              <p className="text-[#5C5B55]">
                Models trained or evaluated on different datasets, repository cohorts, or unavailable
                splits cannot be compared as equivalent to the production baseline above.
              </p>

              {nonComparableBaselineEntries.length > 0 && (
                <ul className="space-y-1 font-[var(--font-mono-label)] text-[11px] text-[#5C5B55]">
                  {nonComparableBaselineEntries.map((entry) => (
                    <li key={entry.name}>
                      • {entry.display_name} ({entry.name}) — status: {entry.status}
                      {entry.reason ? ` (${entry.reason})` : ''}
                    </li>
                  ))}
                </ul>
              )}

              {experimentalModels.length > 0 && (
                <ul className="space-y-1 font-[var(--font-mono-label)] text-[11px] text-[#5C5B55]">
                  {experimentalModels.map((exp) => (
                    <li key={exp.model_id}>
                      • {exp.model_id} [{exp.base_algorithm}] — trained on{' '}
                      {exp.training_repositories.join(', ') || 'external cohort'} (
                      {exp.validation_strategy}
                      {exp.held_out_repository ? `, held out: ${exp.held_out_repository}` : ''}) ·
                      experimental only
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
