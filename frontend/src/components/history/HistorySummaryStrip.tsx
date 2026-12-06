import type { AnalysisHistoryRecord } from '../../data/analysisHistoryData';

interface HistorySummaryStripProps {
  records: AnalysisHistoryRecord[];
}

export function HistorySummaryStrip({ records }: HistorySummaryStripProps) {
  const total = records.length;
  const repoCount = new Set(records.map((r) => r.repoId)).size;
  const avgScore =
    total > 0
      ? Math.round(records.reduce((acc, r) => acc + r.riskScore, 0) / total)
      : 0;
  const highRiskFindings = records.reduce(
    (acc, r) => acc + r.highRiskFileCount,
    0,
  );

  const cards = [
    {
      label: 'Total Analyses',
      value: String(total),
      note: 'In active filter view',
      accent: '#191A17',
    },
    {
      label: 'Repositories Analyzed',
      value: String(repoCount),
      note: 'Distinct demo repos',
      accent: '#C65E3D',
    },
    {
      label: 'Average Risk Score',
      value: `${avgScore}/100`,
      note: 'Historical mean',
      accent: '#D99442',
    },
    {
      label: 'High-Risk Findings',
      value: String(highRiskFindings),
      note: 'Flagged file instances',
      accent: '#D95749',
    },
  ];

  return (
    <section aria-label="Analysis history summary">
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
