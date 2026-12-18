import { AlertTriangle, Database } from 'lucide-react';
import type { MetricsOverviewResponse, SplitStats } from '../../types/api';

function formatDateUtc(rawUtc: string | null | undefined): string {
  if (!rawUtc || !rawUtc.trim()) return 'Unavailable';
  const parsed = Date.parse(rawUtc);
  if (Number.isNaN(parsed)) return rawUtc.trim().slice(0, 10) || 'Unavailable';
  return `${new Date(parsed).toISOString().slice(0, 10)} UTC`;
}

function explainLimitationImpact(text: string): string {
  const lower = text.toLowerCase();
  if (lower.includes('fastapi')) {
    return 'Why this matters: patterns learned from FastAPI’s Python codebase may not generalize cleanly to other repositories or languages without separate evaluation.';
  }
  if (lower.includes('validation') && lower.includes('positive')) {
    return 'Why this matters: tuning a cutoff threshold on only a handful of positive validation commits creates high variance when applied to newer commits.';
  }
  if (lower.includes('180-day') || lower.includes('proxy negative') || lower.includes('bug-free')) {
    return 'Why this matters: bugs fixed after 180 days—or unlinked in issue trackers—are treated as proxy negatives, so negative labels never prove a commit was bug-free.';
  }
  if (lower.includes('calibrated') || lower.includes('vote proportions')) {
    return 'Why this matters: raw Random Forest scores rank relative defect risk rather than calibrated real-world odds.';
  }
  return 'Why this matters: keep this scope boundary in mind before automating merges solely from a commit risk score.';
}

export interface DatasetTransparencySectionProps {
  metrics: MetricsOverviewResponse;
}

export function DatasetTransparencySection({ metrics }: DatasetTransparencySectionProps) {
  const splitOrder: Array<{ key: 'train' | 'validation' | 'test'; label: string }> = [
    { key: 'train', label: 'Training Set' },
    { key: 'validation', label: 'Validation Set' },
    { key: 'test', label: 'Testing Set' },
  ];

  const availableSplits: Array<{ key: 'train' | 'validation' | 'test'; label: string; data: SplitStats }> = [];
  for (const spec of splitOrder) {
    const split = metrics.splits[spec.key];
    if (split) {
      availableSplits.push({ key: spec.key, label: spec.label, data: split });
    }
  }

  const totalEligibleCommits = availableSplits.reduce((acc, s) => acc + s.data.count, 0);
  const totalPositiveCommits = availableSplits.reduce((acc, s) => acc + s.data.positive_count, 0);
  const totalNegativeCommits = availableSplits.reduce((acc, s) => acc + s.data.negative_count, 0);
  const hasSplits = availableSplits.length > 0;

  const baseLimitations = metrics.limitations.length > 0 ? metrics.limitations : [];
  const hasBugFreeExplicit = baseLimitations.some((l) => {
    const lower = l.toLowerCase();
    return (
      lower.includes('bug-free') ||
      lower.includes('defect absence') ||
      lower.includes('proxy negative')
    );
  });
  const combinedLimitations = hasBugFreeExplicit
    ? baseLimitations
    : [
        ...baseLimitations,
        'Negative labels do not prove that a commit was bug-free; they indicate no verified bug-fix was linked within the 180-day observation window.',
      ];

  return (
    <section
      aria-labelledby="dataset-transparency-heading"
      className="space-y-6 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-7"
    >
      {/* Header */}
      <div className="border-b border-[#D8D4C8] pb-5">
        <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
          <Database className="h-3.5 w-3.5" />
          <span>Training Data &amp; Dataset Transparency</span>
        </span>
        <h2
          id="dataset-transparency-heading"
          className="mt-2 font-[var(--font-serif)] text-3xl text-[#191A17]"
        >
          What Data Was Used?
        </h2>
        <p className="mt-2 max-w-3xl text-[14.5px] leading-relaxed text-[#5C5B55]">
          Inspect the exact chronological commit splits, positive/negative SZZ label counts, class
          imbalance distribution, and known data boundaries behind the active production model.
        </p>
      </div>

      {/* Top Metadata Facts */}
      <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Dataset Source
          </dt>
          <dd className="mt-1.5 font-[var(--font-serif)] text-xl text-[#191A17]">
            {metrics.repository_id?.trim() ? `${metrics.repository_id} commits` : 'Unavailable'}
          </dd>
          <p className="mt-1 text-[11.5px] text-[#5C5B55]">
            Supervised Git history &amp; Refined SZZ labels
          </p>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Training Date
          </dt>
          <dd className="mt-1.5 font-[var(--font-serif)] text-xl text-[#191A17]">
            {formatDateUtc(metrics.trained_at_utc)}
          </dd>
          <p className="mt-1 text-[11.5px] text-[#5C5B55]">Saved artifact training timestamp</p>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Labeled Supervised Pool
          </dt>
          <dd className="mt-1.5 font-[var(--font-serif)] text-xl text-[#191A17]">
            {hasSplits ? `${totalEligibleCommits.toLocaleString()} commits` : 'Unavailable'}
          </dd>
          <p className="mt-1 text-[11.5px] text-[#5C5B55]">
            {hasSplits
              ? `${totalPositiveCommits} positive · ${totalNegativeCommits.toLocaleString()} negative`
              : 'Split counts not reported'}
            {typeof metrics.unknown_excluded_count === 'number' &&
            metrics.unknown_excluded_count > 0
              ? ` (${metrics.unknown_excluded_count.toLocaleString()} unknown excluded)`
              : ''}
          </p>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Evaluation Methodology
          </dt>
          <dd className="mt-1.5 font-[var(--font-serif)] text-xl text-[#191A17]">
            Chronological Split
          </dd>
          <p className="mt-1 text-[11.5px] text-[#5C5B55]">
            Time-ordered train -&gt; validation -&gt; untouched test; no future leakage
          </p>
        </div>
      </dl>

      {/* Split Cards + Class Imbalance Distribution */}
      {!hasSplits ? (
        <div
          role="status"
          className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-6 text-center text-[13.5px] text-[#5C5B55]"
        >
          Dataset split counts and distribution metadata are unavailable from the backend response.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left: Per-Split Exact Sizes */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:col-span-6">
            {availableSplits.map(({ key, label, data }) => (
              <div
                key={key}
                data-testid={`dataset-split-card-${key}`}
                className="flex flex-col justify-between border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4"
              >
                <div>
                  <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                    {label}
                  </span>
                  <p className="mt-1.5 font-[var(--font-serif)] text-3xl text-[#191A17]">
                    {data.count.toLocaleString()}
                    <span className="ml-1 font-[var(--font-mono-label)] text-[11px] text-[#5C5B55]">
                      commits
                    </span>
                  </p>
                  <dl className="mt-3 space-y-1 border-t border-[#D8D4C8] pt-2.5 font-[var(--font-mono-label)] text-[11px]">
                    <div className="flex justify-between">
                      <dt className="text-[#B83B2E]">Positive</dt>
                      <dd className="font-medium text-[#191A17]">
                        {data.positive_count.toLocaleString()}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-[#4B6B54]">Negative</dt>
                      <dd className="font-medium text-[#191A17]">
                        {data.negative_count.toLocaleString()}
                      </dd>
                    </div>
                    <div className="flex justify-between text-[10px] text-[#77766F]">
                      <dt>Positive rate</dt>
                      <dd>{(data.positive_rate * 100).toFixed(2)}%</dd>
                    </div>
                  </dl>
                </div>

                {data.warning && (
                  <p className="mt-3 border border-[#D99442]/45 bg-[#D99442]/12 px-2.5 py-2 text-[11px] leading-snug text-[#9A631A]">
                    {data.warning}
                  </p>
                )}
              </div>
            ))}
          </div>

          {/* Right: Visual Distribution + Imbalance Explanation */}
          <div className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] lg:col-span-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-3">
              <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#C65E3D] uppercase">
                Class Imbalance Distribution
              </span>
              <span className="font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
                Positive vs. Proxy-Negative Share
              </span>
            </div>

            <div className="mt-4 space-y-4">
              {availableSplits.map(({ key, label, data }) => {
                const safeTotal = Math.max(1, data.count);
                const posPct = (data.positive_count / safeTotal) * 100;
                const negPct = 100 - posPct;
                // Keep ultra-rare positive slivers visibly rendered at >= 2% bar width while showing exact numerical % in label
                const posWidth = data.positive_count > 0 ? Math.max(2, posPct) : 0;
                const negWidth = Math.max(0, 100 - posWidth);
                return (
                  <div key={key} aria-label={`${label} class distribution`}>
                    <div className="mb-1 flex flex-wrap justify-between gap-2 font-[var(--font-mono-label)] text-[11px]">
                      <span className="text-[#F3F1E8]">{label}</span>
                      <span className="text-[#A8A69E]">
                        {data.positive_count} pos ({posPct.toFixed(2)}%) ·{' '}
                        {data.negative_count.toLocaleString()} neg ({negPct.toFixed(2)}%)
                      </span>
                    </div>
                    <div
                      className="flex h-3 w-full overflow-hidden border border-[#31322C] bg-[#232420]"
                      role="img"
                      aria-label={`${label}: ${data.positive_count} positive, ${data.negative_count} negative`}
                    >
                      {posWidth > 0 && (
                        <div
                          className="h-full bg-[#D95749]"
                          style={{ width: `${posWidth}%` }}
                          title={`Positive: ${data.positive_count} (${posPct.toFixed(2)}%)`}
                        />
                      )}
                      {negWidth > 0 && (
                        <div
                          className="h-full bg-[#72947B]"
                          style={{ width: `${negWidth}%` }}
                          title={`Negative: ${data.negative_count} (${negPct.toFixed(2)}%)`}
                        />
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-4 flex items-center gap-5 font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 bg-[#D95749]" />
                Positive (Bug-Introducing)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 bg-[#72947B]" />
                Negative (180d Proxy-Negative)
              </span>
            </div>

            <p className="mt-4 border-t border-[#31322C] pt-3.5 text-[12.5px] leading-relaxed text-[#D8D4C8]">
              The dataset contains substantially more negative examples than positive examples. This
              imbalance affects how evaluation metrics should be interpreted—naive accuracy would
              exceed 97% even for a model that predicts zero defects.
            </p>
          </div>
        </div>
      )}

      {/* Dataset Limitations & Impact */}
      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-5">
        <div className="flex items-center gap-2 border-b border-[#D8D4C8] pb-3">
          <AlertTriangle className="h-4 w-4 text-[#C65E3D]" />
          <h3 className="font-[var(--font-serif)] text-xl text-[#191A17]">
            Dataset Limitations &amp; Why They Matter
          </h3>
        </div>

        <ul className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {combinedLimitations.map((limitation) => (
            <li
              key={limitation}
              className="border border-[#D8D4C8] bg-[#F3F1E8] p-3.5 text-[13px] leading-relaxed"
            >
              <p className="font-medium text-[#191A17]">{limitation}</p>
              <p className="mt-1.5 text-[12px] text-[#5C5B55]">
                {explainLimitationImpact(limitation)}
              </p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
