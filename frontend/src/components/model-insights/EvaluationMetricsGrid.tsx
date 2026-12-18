import { BarChart3, ChevronDown, Info } from 'lucide-react';
import { useState } from 'react';
import type { ConfusionCounts, MetricsOverviewResponse } from '../../types/api';

type EvalSplit = 'test' | 'validation';

interface MetricCardDescriptor {
  key: 'roc_auc' | 'pr_auc' | 'precision' | 'recall' | 'f1_score' | 'confusion_matrix';
  name: string;
  valueLabel: string;
  secondaryValueLabel: string;
  simpleExplanation: string;
  whatItTellsUs: string;
  whatItMeansDetail: string;
  whyImportantDetail: string;
  howToInterpretDetail: string;
  guardrailNote?: string;
  confusionCounts?: ConfusionCounts | null;
}

function formatMetric(value: number | null | undefined, digits = 3): string {
  if (typeof value !== 'number' || Number.isNaN(value)) return 'Unavailable';
  return value.toFixed(digits);
}

function formatPercent(value: number | null | undefined): string {
  if (typeof value !== 'number' || Number.isNaN(value)) return '';
  return ` (${(value * 100).toFixed(1)}%)`;
}

export interface EvaluationMetricsGridProps {
  metrics: MetricsOverviewResponse;
}

export function EvaluationMetricsGrid({ metrics }: EvaluationMetricsGridProps) {
  const [selectedSplit, setSelectedSplit] = useState<EvalSplit>('test');
  const [expandedCards, setExpandedCards] = useState<Record<string, boolean>>({});

  const selectedModel = metrics.models.find((m) => m.name === metrics.selected_model_name);
  const testSnapshot = selectedModel?.test_metrics;
  const valSnapshot = selectedModel?.validation_metrics;
  const activeSnapshot = selectedSplit === 'test' ? testSnapshot : valSnapshot;
  const companionSnapshot = selectedSplit === 'test' ? valSnapshot : testSnapshot;

  const modelCmEntry = metrics.confusion_matrices[metrics.selected_model_name];
  const activeCm = selectedSplit === 'test' ? modelCmEntry?.test : modelCmEntry?.validation;
  const companionCm = selectedSplit === 'test' ? modelCmEntry?.validation : modelCmEntry?.test;

  const activeSplitInfo = metrics.splits[selectedSplit];
  const evaluationDatasetLabel =
    selectedSplit === 'test'
      ? activeSplitInfo
        ? `Held-Out Test Set (${activeSplitInfo.count.toLocaleString()} commits)`
        : 'Held-Out Test Set'
      : activeSplitInfo
        ? `Validation Set (${activeSplitInfo.count.toLocaleString()} commits)`
        : 'Validation Set';

  const companionPrefix = selectedSplit === 'test' ? 'Validation' : 'Test';
  const thresholdText =
    typeof metrics.selected_threshold === 'number' && !Number.isNaN(metrics.selected_threshold)
      ? metrics.selected_threshold.toFixed(2)
      : 'configured';

  const cards: MetricCardDescriptor[] = [
    {
      key: 'roc_auc',
      name: 'ROC-AUC',
      valueLabel: formatMetric(activeSnapshot?.roc_auc),
      secondaryValueLabel: `${companionPrefix} ROC-AUC: ${formatMetric(companionSnapshot?.roc_auc)}`,
      simpleExplanation:
        'Measures how well the model ranks bug-prone commits above non-bug-prone commits across different classification thresholds.',
      whatItTellsUs:
        typeof activeSnapshot?.roc_auc === 'number'
          ? `A score of ${activeSnapshot.roc_auc.toFixed(3)} indicates strong ranking separation between risky and non-buggy commits before a hard threshold is applied.`
          : 'ROC-AUC ranking metrics are unavailable for this split.',
      whatItMeansDetail:
        'ROC-AUC evaluates pairwise ordering: if you pick one positive commit and one negative commit at random, it measures the chance the model scores the risky commit higher.',
      whyImportantDetail:
        'Because risk ranking is independent of any single cutoff, ROC-AUC verifies whether the model extracts real signal rather than random guesses (0.500 baseline).',
      howToInterpretDetail:
        'Do not read ROC-AUC as overall accuracy or percentage of correct flags. On imbalanced commits, a high ROC-AUC can still coexist with missed positives at a strict cutoff.',
      guardrailNote:
        'Ranking metric only — never equivalent to classification accuracy.',
    },
    {
      key: 'pr_auc',
      name: 'PR-AUC',
      valueLabel: formatMetric(activeSnapshot?.pr_auc),
      secondaryValueLabel: `${companionPrefix} PR-AUC: ${formatMetric(companionSnapshot?.pr_auc)}`,
      simpleExplanation:
        'Measures the balance between finding positive examples and avoiding false alarms, particularly useful when positive examples are rare.',
      whatItTellsUs:
        typeof activeSnapshot?.pr_auc === 'number'
          ? `At ${activeSnapshot.pr_auc.toFixed(3)} (vs ~${((activeSplitInfo?.positive_rate ?? 0.01) * 100).toFixed(1)}% baseline rate), the model concentrates true defects well above random chance.`
          : 'PR-AUC precision-recall metrics are unavailable for this split.',
      whatItMeansDetail:
        'PR-AUC summarizes the Precision–Recall trade-off across thresholds and intentionally focuses on the rare bug-prone positive class.',
      whyImportantDetail:
        'When ~97–99% of commits are negative, Accuracy and ROC-AUC can look optimistic while Precision collapses. PR-AUC exposes real false-alarm trade-offs.',
      howToInterpretDetail:
        'Compare PR-AUC directly against the dataset’s positive prevalence rate rather than expecting 1.0. Test PR-AUC reflects unseen performance; Validation PR-AUC reflects model selection performance.',
    },
    {
      key: 'precision',
      name: 'Precision',
      valueLabel: formatMetric(activeSnapshot?.precision),
      secondaryValueLabel: `${companionPrefix} Precision: ${formatMetric(companionSnapshot?.precision)}${formatPercent(activeSnapshot?.precision)}`,
      simpleExplanation:
        'Of the commits predicted as positive, how many were actually positive?',
      whatItTellsUs:
        typeof activeSnapshot?.precision === 'number'
          ? `At threshold ${thresholdText}, ${(activeSnapshot.precision * 100).toFixed(1)}% of flagged elevated-risk commits were verified bug-introducing commits.`
          : 'Precision values are unavailable for this split.',
      whatItMeansDetail:
        'Precision equals True Positives divided by all commits flagged above the decision threshold (TP / (TP + FP)).',
      whyImportantDetail:
        'High precision keeps developer alert fatigue low—reviewers trust warnings when flagged commits genuinely deserve closer inspection.',
      howToInterpretDetail:
        'Setting a strict cutoff like 0.70 favors Precision (fewer false alarms), usually at the expense of lower Recall.',
    },
    {
      key: 'recall',
      name: 'Recall',
      valueLabel: formatMetric(activeSnapshot?.recall),
      secondaryValueLabel: `${companionPrefix} Recall: ${formatMetric(companionSnapshot?.recall)}${formatPercent(activeSnapshot?.recall)}`,
      simpleExplanation:
        'Of the actual positive commits, how many did the model identify?',
      whatItTellsUs:
        typeof activeSnapshot?.recall === 'number'
          ? `At threshold ${thresholdText}, the classifier caught ${(activeSnapshot.recall * 100).toFixed(1)}% of real bug-prone commits on this split.`
          : 'Recall values are unavailable for this split.',
      whatItMeansDetail:
        'Recall measures defect capture coverage: True Positives divided by all true positive commits in the split (TP / (TP + FN)).',
      whyImportantDetail:
        'Recall shows how many risky commits slip below the threshold undetected and therefore still require normal review and CI tests.',
      howToInterpretDetail:
        'Low Recall at a strict threshold means the model acts as a conservative high-confidence detector rather than an exhaustive safety net.',
    },
    {
      key: 'f1_score',
      name: 'F1-Score',
      valueLabel: formatMetric(activeSnapshot?.f1_score),
      secondaryValueLabel: `${companionPrefix} F1-Score: ${formatMetric(companionSnapshot?.f1_score)}`,
      simpleExplanation: 'A combined measure of precision and recall.',
      whatItTellsUs:
        typeof activeSnapshot?.f1_score === 'number'
          ? `F1-Score (${activeSnapshot.f1_score.toFixed(3)}) reflects the harmonic balance between ${formatMetric(activeSnapshot.precision)} Precision and ${formatMetric(activeSnapshot.recall)} Recall.`
          : 'F1-Score metrics are unavailable for this split.',
      whatItMeansDetail:
        'F1 is the harmonic mean of Precision and Recall, meaning both false alarms and missed defects penalize the score.',
      whyImportantDetail:
        'Unlike simple Accuracy, F1 prevents trivial all-negative classifiers from appearing strong on rare-event datasets.',
      howToInterpretDetail:
        'F1 is depressed whenever Recall is low, even when Precision is high—inspect the Confusion Matrix counts alongside F1.',
    },
    {
      key: 'confusion_matrix',
      name: 'Confusion Matrix',
      valueLabel: activeCm
        ? `${activeCm.tp} TP · ${activeCm.fp} FP · ${activeCm.fn} FN · ${activeCm.tn} TN`
        : 'Unavailable',
      secondaryValueLabel: companionCm
        ? `${companionPrefix}: ${companionCm.tp} TP / ${companionCm.fp} FP / ${companionCm.fn} FN / ${companionCm.tn} TN`
        : `${companionPrefix}: Unavailable`,
      simpleExplanation:
        'Shows exact counts of correct flags, false alarms, missed bug-prone commits, and low-risk clearances at the frozen threshold.',
      whatItTellsUs: activeCm
        ? `${activeCm.tp + activeCm.fp} commit(s) exceeded threshold ${thresholdText} (${activeCm.tp} true defect(s), ${activeCm.fp} false alarm(s)); ${activeCm.fn} risky commit(s) scored below cutoff.`
        : 'Confusion matrix counts are unavailable for this split.',
      whatItMeansDetail:
        'It splits all evaluated commits into four mutually exclusive outcomes: True Positives (TP), False Positives (FP), False Negatives (FN), and True Negatives (TN).',
      whyImportantDetail:
        'Counts turn abstract ratios into concrete numbers of commits a reviewer actually sees or misses.',
      howToInterpretDetail:
        'Compare TP against (TP + FN) to see captured bugs, and FP against (TP + FP) to see alert noise at the active threshold.',
      confusionCounts: activeCm,
    },
  ];

  const toggleExpand = (key: string) => {
    setExpandedCards((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <section
      aria-labelledby="model-performance-heading"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-7"
    >
      {/* Header + Split Switcher */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] pb-5 lg:flex-row lg:items-end">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <BarChart3 className="h-3.5 w-3.5" />
            <span>Model Performance &amp; Interpretation</span>
          </span>
          <h2
            id="model-performance-heading"
            className="mt-2 font-[var(--font-serif)] text-3xl text-[#191A17]"
          >
            How Well Does the Model Perform?
          </h2>
          <p className="mt-2 text-[14.5px] leading-relaxed text-[#5C5B55]">
            Live evaluation results from the saved{' '}
            <strong className="text-[#191A17]">{metrics.selected_model_display_name}</strong>{' '}
            pipeline evaluated on chronological splits from{' '}
            <span className="font-[var(--font-mono-code)] text-[#191A17]">
              {metrics.repository_id}
            </span>
            . Because defect commits are rare, precision-recall balance and confusion counts matter
            far more than raw accuracy.
          </p>
        </div>

        <div
          role="group"
          aria-label="Select evaluation split"
          className="inline-flex shrink-0 border border-[#D8D4C8] bg-[#EAE7DC]/60 p-1"
        >
          <button
            type="button"
            onClick={() => setSelectedSplit('test')}
            aria-pressed={selectedSplit === 'test'}
            className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
              selectedSplit === 'test'
                ? 'bg-[#1B1C19] text-[#F3F1E8]'
                : 'text-[#5C5B55] hover:text-[#191A17]'
            }`}
          >
            Held-Out Test Set
          </button>
          <button
            type="button"
            onClick={() => setSelectedSplit('validation')}
            aria-pressed={selectedSplit === 'validation'}
            className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
              selectedSplit === 'validation'
                ? 'bg-[#1B1C19] text-[#F3F1E8]'
                : 'text-[#5C5B55] hover:text-[#191A17]'
            }`}
          >
            Validation Set
          </button>
        </div>
      </div>

      {/* Explicit ROC-AUC != Accuracy Guardrail */}
      <div
        role="note"
        className="flex items-start gap-3 border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
        <p>
          <strong>Important Interpretation Rule:</strong> ROC-AUC is a threshold-independent ranking
          score—it is <strong>not</strong> prediction accuracy. Even with a high Test ROC-AUC, only
          actual threshold-level Precision, Recall, and Confusion Matrix counts show how many commits
          are caught at threshold {thresholdText}.
        </p>
      </div>

      {!selectedModel ? (
        <div
          role="status"
          className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-6 text-center text-[13.5px] text-[#5C5B55]"
        >
          Saved evaluation metrics for{' '}
          <span className="font-[var(--font-mono-code)] text-[#191A17]">
            {metrics.selected_model_name || 'the active model'}
          </span>{' '}
          are unavailable in the backend response.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {cards.map((card) => {
            const isExpanded = Boolean(expandedCards[card.key]);
            const panelId = `metric-guide-${card.key}`;
            return (
              <article
                key={card.key}
                aria-label={`${card.name} evaluation card`}
                className="flex flex-col justify-between border border-[#D8D4C8] bg-[#EAE7DC]/40 p-5"
              >
                <div>
                  {/* 1. Metric Name + 5. Evaluation Dataset */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-3">
                    <h3 className="font-[var(--font-mono-label)] text-[11px] font-semibold tracking-[0.14em] text-[#191A17] uppercase">
                      {card.name}
                    </h3>
                    <span className="border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#5C5B55]">
                      {evaluationDatasetLabel}
                    </span>
                  </div>

                  {/* 2. Actual Value (or 2x2 Confusion Matrix grid) */}
                  {card.key === 'confusion_matrix' && card.confusionCounts ? (
                    <div className="mt-3 grid grid-cols-2 gap-2 font-[var(--font-mono-label)] text-[11px]">
                      <div className="border border-[#72947B]/45 bg-[#72947B]/10 p-2.5">
                        <span className="block text-[9.5px] text-[#4B6B54] uppercase">
                          True Positive (TP)
                        </span>
                        <span className="mt-0.5 block font-[var(--font-serif)] text-2xl text-[#191A17]">
                          {card.confusionCounts.tp}
                        </span>
                      </div>
                      <div className="border border-[#D99442]/45 bg-[#D99442]/10 p-2.5">
                        <span className="block text-[9.5px] text-[#9A631A] uppercase">
                          False Positive (FP)
                        </span>
                        <span className="mt-0.5 block font-[var(--font-serif)] text-2xl text-[#191A17]">
                          {card.confusionCounts.fp}
                        </span>
                      </div>
                      <div className="border border-[#D95749]/45 bg-[#D95749]/10 p-2.5">
                        <span className="block text-[9.5px] text-[#B83B2E] uppercase">
                          False Negative (FN)
                        </span>
                        <span className="mt-0.5 block font-[var(--font-serif)] text-2xl text-[#191A17]">
                          {card.confusionCounts.fn}
                        </span>
                      </div>
                      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-2.5">
                        <span className="block text-[9.5px] text-[#5C5B55] uppercase">
                          True Negative (TN)
                        </span>
                        <span className="mt-0.5 block font-[var(--font-serif)] text-2xl text-[#191A17]">
                          {card.confusionCounts.tn}
                        </span>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-3 font-[var(--font-serif)] text-4xl leading-none text-[#191A17]">
                      {card.valueLabel}
                    </p>
                  )}

                  <p className="mt-2 font-[var(--font-mono-label)] text-[10.5px] text-[#5C5B55]">
                    {card.secondaryValueLabel}
                  </p>

                  {/* 3. Simple Explanation */}
                  <p className="mt-3 border-t border-[#D8D4C8] pt-3 text-[13px] leading-relaxed font-medium text-[#191A17]">
                    {card.simpleExplanation}
                  </p>

                  {/* 4. What the metric tells us */}
                  <p className="mt-2 text-[12.5px] leading-relaxed text-[#5C5B55]">
                    <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#77766F] uppercase">
                      What this tells us:{' '}
                    </span>
                    {card.whatItTellsUs}
                  </p>

                  {card.guardrailNote && (
                    <p className="mt-2 font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D]">
                      {card.guardrailNote}
                    </p>
                  )}
                </div>

                {/* Expandable 3-Question Guide */}
                <div className="mt-4 border-t border-[#D8D4C8] pt-3">
                  <button
                    type="button"
                    onClick={() => toggleExpand(card.key)}
                    aria-expanded={isExpanded}
                    aria-controls={panelId}
                    className="flex w-full cursor-pointer items-center justify-between text-left font-[var(--font-mono-label)] text-[10.5px] tracking-[0.1em] text-[#C65E3D] uppercase hover:text-[#191A17]"
                  >
                    <span>{isExpanded ? 'Hide detailed guide' : 'Learn how to read this metric'}</span>
                    <ChevronDown
                      className={`h-3.5 w-3.5 transition-transform ${
                        isExpanded ? 'rotate-180' : ''
                      }`}
                    />
                  </button>

                  {isExpanded && (
                    <div
                      id={panelId}
                      className="mt-3 space-y-2.5 border border-[#D8D4C8] bg-[#F3F1E8] p-3 text-[12px] leading-relaxed text-[#5C5B55]"
                    >
                      <div>
                        <p className="font-[var(--font-mono-label)] text-[10px] font-medium text-[#191A17] uppercase">
                          What does this metric mean?
                        </p>
                        <p className="mt-0.5">{card.whatItMeansDetail}</p>
                      </div>
                      <div>
                        <p className="font-[var(--font-mono-label)] text-[10px] font-medium text-[#191A17] uppercase">
                          Why is this metric important?
                        </p>
                        <p className="mt-0.5">{card.whyImportantDetail}</p>
                      </div>
                      <div>
                        <p className="font-[var(--font-mono-label)] text-[10px] font-medium text-[#191A17] uppercase">
                          How should I interpret this result?
                        </p>
                        <p className="mt-0.5">{card.howToInterpretDetail}</p>
                      </div>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
