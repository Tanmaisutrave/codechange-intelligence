import type { HistoryRiskTierFilter, HistorySummaryStats } from '../../types/api';

interface HistorySummaryStripProps {
  summary: HistorySummaryStats;
  activeRiskTier: HistoryRiskTierFilter;
  activeRepoFilter: string;
  onSelectRiskTier: (tier: HistoryRiskTierFilter) => void;
  onClearRepoFilter?: () => void;
}

export function HistorySummaryStrip({
  summary,
  activeRiskTier,
  activeRepoFilter,
  onSelectRiskTier,
  onClearRepoFilter,
}: HistorySummaryStripProps) {
  const highSelected =
    activeRiskTier === 'HIGH' || activeRiskTier === 'CRITICAL';

  const cards: Array<{
    key: string;
    label: string;
    value: number;
    note: string;
    accent: string;
    pressed: boolean;
    onClick: () => void;
  }> = [
    {
      key: 'ALL',
      label: 'Total Analyses',
      value: summary.total_records,
      note:
        summary.scope === 'filtered'
          ? 'Matching active filters'
          : `${summary.distinct_commits} distinct commit(s)`,
      accent: '#191A17',
      pressed: activeRiskTier === 'ALL',
      onClick: () => onSelectRiskTier('ALL'),
    },
    {
      key: 'HIGH',
      label: 'High Risk',
      value: summary.high_risk_count,
      note:
        summary.critical_risk_count > 0
          ? `Includes ${summary.critical_risk_count} Critical (>= 0.85)`
          : 'Threshold-exceeding runs',
      accent: '#B83A2D',
      pressed: highSelected,
      onClick: () => onSelectRiskTier(highSelected ? 'ALL' : 'HIGH'),
    },
    {
      key: 'MEDIUM',
      label: 'Medium Risk',
      value: summary.medium_risk_count,
      note: 'Moderate probability (0.35–0.69)',
      accent: '#B57214',
      pressed: activeRiskTier === 'MEDIUM',
      onClick: () =>
        onSelectRiskTier(activeRiskTier === 'MEDIUM' ? 'ALL' : 'MEDIUM'),
    },
    {
      key: 'LOW',
      label: 'Low Risk',
      value: summary.low_risk_count,
      note: 'Below 0.35 risk score',
      accent: '#356B45',
      pressed: activeRiskTier === 'LOW',
      onClick: () =>
        onSelectRiskTier(activeRiskTier === 'LOW' ? 'ALL' : 'LOW'),
    },
    {
      key: 'REPOS',
      label: 'Repositories Analyzed',
      value: summary.distinct_repositories,
      note: `${summary.distinct_commits} unique commit SHA(s)`,
      accent: '#C65E3D',
      pressed: Boolean(activeRepoFilter),
      onClick: () => {
        if (activeRepoFilter && onClearRepoFilter) {
          onClearRepoFilter();
        }
      },
    },
  ];

  return (
    <section aria-label="Analysis history summary">
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        {cards.map((card) => (
          <button
            key={card.key}
            type="button"
            onClick={card.onClick}
            aria-pressed={card.pressed}
            className={`cursor-pointer border p-4 text-left transition-colors ${
              card.pressed
                ? 'border-[#C65E3D] bg-[#EAE7DC]/85'
                : 'border-[#D8D4C8] bg-[#F3F1E8] hover:border-[#191A17]/40'
            }`}
          >
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              {card.label}
            </span>
            <p
              className="mt-2 font-[var(--font-serif)] text-3xl leading-none"
              style={{ color: card.accent }}
            >
              {card.value}
            </p>
            <p className="mt-2 border-t border-[#D8D4C8] pt-2 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              {card.note}
            </p>
          </button>
        ))}
      </div>
    </section>
  );
}
