import type { FileRiskRecord } from '../../data/fileRiskData';

interface FileRiskSummaryStripProps {
  files: FileRiskRecord[];
}

export function FileRiskSummaryStrip({ files }: FileRiskSummaryStripProps) {
  const total = files.length;
  const highRiskCount = files.filter(
    (f) => f.riskTier === 'Critical' || f.riskTier === 'High',
  ).length;
  const avgRisk =
    total > 0
      ? Math.round(files.reduce((sum, f) => sum + f.riskScore, 0) / total)
      : 0;
  const testingNeeded = files.filter((f) => f.requiresTesting).length;

  const cards = [
    {
      label: 'Total Files Analyzed',
      value: String(total),
      note: 'Across current scope',
      accent: '#191A17',
    },
    {
      label: 'High-Risk Files',
      value: String(highRiskCount),
      note: 'Critical & High tiers',
      accent: '#D95749',
    },
    {
      label: 'Average File Risk',
      value: `${avgRisk}/100`,
      note: 'Simulated composite index',
      accent: '#C65E3D',
    },
    {
      label: 'Require Additional Testing',
      value: String(testingNeeded),
      note: 'Targeted verification focus',
      accent: '#D99442',
    },
  ];

  return (
    <section aria-label="File risk summary">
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
