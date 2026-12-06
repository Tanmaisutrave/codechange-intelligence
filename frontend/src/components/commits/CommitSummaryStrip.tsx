import type { CommitRecord } from '../../data/commitData';

interface CommitSummaryStripProps {
  commits: CommitRecord[];
}

export function CommitSummaryStrip({ commits }: CommitSummaryStripProps) {
  const total = commits.length;
  const highRiskCount = commits.filter(
    (c) => c.riskTier === 'Critical' || c.riskTier === 'High',
  ).length;
  const avgScore =
    total > 0
      ? Math.round(commits.reduce((acc, c) => acc + c.riskScore, 0) / total)
      : 0;
  const reviewCount = commits.filter((c) => c.requiresReview).length;

  const cards = [
    {
      label: 'Total Commits Analyzed',
      value: String(total),
      note: 'In current filter scope',
      accent: '#191A17',
    },
    {
      label: 'High-Risk Commits',
      value: String(highRiskCount),
      note: 'High or Critical tier',
      accent: '#D95749',
    },
    {
      label: 'Average Risk Score',
      value: `${avgScore}/100`,
      note: 'Simulated weighted mean',
      accent: '#C65E3D',
    },
    {
      label: 'Commits Requiring Review',
      value: String(reviewCount),
      note: 'Flagged for peer focus',
      accent: '#D99442',
    },
  ];

  return (
    <section aria-label="Commit summary metrics">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="border border-[#D8D4C8] bg-[#F3F1E8] p-5"
          >
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              {card.label}
            </span>
            <p
              className="mt-2.5 font-[var(--font-serif)] text-4xl leading-none"
              style={{ color: card.accent }}
            >
              {card.value}
            </p>
            <p className="mt-2.5 border-t border-[#D8D4C8] pt-2.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              {card.note}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
