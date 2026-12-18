import { AlertTriangle, ShieldAlert } from 'lucide-react';
import type { MetricsOverviewResponse } from '../../types/api';

interface LimitationPillar {
  key: string;
  title: string;
  headline: string;
  whatItMeans: string;
  whyItMatters: string;
  howToInterpret: string;
}

export interface KnownLimitationsSectionProps {
  metrics: MetricsOverviewResponse;
}

export function KnownLimitationsSection({ metrics }: KnownLimitationsSectionProps) {
  const valPositives = metrics.splits.validation?.positive_count;
  const repoSource = metrics.repository_id?.trim() || 'FastAPI';
  const thresholdLabel =
    typeof metrics.selected_threshold === 'number' && !Number.isNaN(metrics.selected_threshold)
      ? metrics.selected_threshold.toFixed(2)
      : '0.70';

  const pillars: LimitationPillar[] = [
    {
      key: 'training-data',
      title: 'Training Data Limitations',
      headline: `The production model was trained on ${
        repoSource.toLowerCase() === 'fastapi' ? 'FastAPI' : repoSource
      } commit history. Cross-repository generalization is not established.`,
      whatItMeans:
        'Feature distributions, coding conventions, and issue-linking workflows reflect a single historical codebase rather than a multi-repo sample.',
      whyItMatters:
        'Repositories using other programming languages or team structures experience feature drift and different defect base rates.',
      howToInterpret:
        'Treat predictions on onboarded external repositories as advisory signals and consult the Cross-Repository Evaluation section below.',
    },
    {
      key: 'validation-positives',
      title: 'Limited Validation Positives',
      headline:
        typeof valPositives === 'number'
          ? `The validation dataset contains only ${valPositives === 4 ? 'four' : valPositives} positive commits, which makes threshold evaluation uncertain.`
          : 'The validation dataset contains very few positive commits, which makes threshold evaluation uncertain.',
      whatItMeans:
        'Only a small number of confirmed bug-introducing commits fell inside the chronological validation slice used before freezing the cutoff.',
      whyItMatters:
        'Precision, recall, and F1 scores estimated on a handful of positive commits carry high statistical variance.',
      howToInterpret:
        'Inspect held-out Test ROC-AUC, Test PR-AUC, and exact Confusion Matrix counts together instead of over-weighting single-split F1.',
    },
    {
      key: 'probability-calibration',
      title: 'Probability Calibration',
      headline: metrics.probability_calibrated
        ? 'The production model reports post-hoc calibrated defect risk probabilities.'
        : 'The production model uses uncalibrated tree-vote probabilities.',
      whatItMeans: metrics.probability_calibrated
        ? 'Raw classifier scores were post-calibrated to match observed positive event rates.'
        : 'Random Forest outputs reflect class-weighted ensemble tree vote shares rather than Platt or isotonic calibrated odds.',
      whyItMatters:
        'Uncalibrated scores order riskier commits reliably, yet a score such as 0.72 does not guarantee a literal 72% defect rate.',
      howToInterpret: `Compare commit scores against the frozen ${thresholdLabel} cutoff to prioritize code review rather than assuming exact failure probabilities.`,
    },
    {
      key: 'proxy-negatives',
      title: 'Proxy-Negative Labels',
      headline:
        'Negative labels represent commits without an observed bug during the 180-day observation window. They are not proof of bug absence.',
      whatItMeans:
        'Refined SZZ assigns a negative label (0) when no verified bug-fix commit traced back to that change within 180 days.',
      whyItMatters:
        'Latent bugs fixed beyond 180 days—or never linked to an issue/PR—remain unlabeled as proxy negatives in training and testing.',
      howToInterpret:
        'A low risk score never eliminates the need for automated tests or peer review; treat it only as absence of elevated historical warning signs.',
    },
  ];

  // Surface any extra backend limitation note not already covered by the 4 pillars
  const extraBackendNotes = metrics.limitations.filter((raw) => {
    const lower = raw.toLowerCase();
    const coveredByTraining = lower.includes('fastapi') || lower.includes('generalization');
    const coveredByVal = lower.includes('validation') && lower.includes('positive');
    const coveredByCal = lower.includes('calibrat') || lower.includes('tree vote');
    const coveredByProxy =
      lower.includes('180-day') || lower.includes('proxy negative') || lower.includes('defect absence');
    return !(coveredByTraining || coveredByVal || coveredByCal || coveredByProxy);
  });

  return (
    <section
      aria-labelledby="known-limitations-heading"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-7"
    >
      <div className="border-b border-[#D8D4C8] pb-4">
        <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
          <ShieldAlert className="h-3.5 w-3.5" />
          <span>Model Boundaries &amp; Responsible Interpretation</span>
        </span>
        <h2
          id="known-limitations-heading"
          className="mt-1.5 font-[var(--font-serif)] text-3xl text-[#191A17]"
        >
          What Should You Know About This Model?
        </h2>
        <p className="mt-2 max-w-3xl text-[14.5px] leading-relaxed text-[#5C5B55]">
          Review these core constraints before using commit-level predictions or SHAP attributions in
          your engineering workflow.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {pillars.map((pillar) => (
          <article
            key={pillar.key}
            aria-label={pillar.title}
            className="flex flex-col justify-between border border-[#D8D4C8] bg-[#EAE7DC]/45 p-5"
          >
            <div>
              <h3 className="font-[var(--font-serif)] text-xl text-[#191A17]">
                {pillar.title}
              </h3>
              <p className="mt-2 border-b border-[#D8D4C8] pb-3 text-[13.5px] font-medium leading-relaxed text-[#191A17]">
                {pillar.headline}
              </p>

              <dl className="mt-3 space-y-2.5 text-[12.5px] leading-relaxed">
                <div>
                  <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#77766F] uppercase">
                    What it means
                  </dt>
                  <dd className="mt-0.5 text-[#5C5B55]">{pillar.whatItMeans}</dd>
                </div>
                <div>
                  <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#77766F] uppercase">
                    Why it matters
                  </dt>
                  <dd className="mt-0.5 text-[#5C5B55]">{pillar.whyItMatters}</dd>
                </div>
                <div>
                  <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#C65E3D] uppercase">
                    How to interpret results
                  </dt>
                  <dd className="mt-0.5 text-[#191A17]">{pillar.howToInterpret}</dd>
                </div>
              </dl>
            </div>
          </article>
        ))}
      </div>

      {extraBackendNotes.length > 0 && (
        <div className="border border-[#D99442]/45 bg-[#D99442]/10 p-4">
          <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] text-[#9A631A] uppercase">
            <AlertTriangle className="h-3.5 w-3.5" />
            <span>Additional Backend Advisory Notes</span>
          </div>
          <ul className="mt-2 space-y-1.5 text-[13px] text-[#191A17]">
            {extraBackendNotes.map((note) => (
              <li key={note}>• {note}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
