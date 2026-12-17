import type { FileRiskCategory, RepositoryFileRiskResponse } from '../../types/api';
import { FILE_RISK_CATEGORY_COLORS } from '../../utils/fileRiskHelpers';

interface FileRiskSummaryStripProps {
  response: RepositoryFileRiskResponse;
  activeCategory: 'ALL' | FileRiskCategory;
  onSelectCategory?: (category: 'ALL' | FileRiskCategory) => void;
}

export function FileRiskSummaryStrip({
  response,
  activeCategory,
  onSelectCategory,
}: FileRiskSummaryStripProps) {
  const showUnavailable = response.unavailable_count > 0;

  const cards: Array<{
    key: 'ALL' | FileRiskCategory;
    label: string;
    value: number;
    note: string;
    accent: string;
  }> = [
    {
      key: 'ALL',
      label: 'Total Files',
      value: response.total_files,
      note: `${Object.keys(response.language_counts).length} detected language(s)`,
      accent: '#191A17',
    },
    {
      key: 'HIGH',
      label: 'High Risk Files',
      value: response.high_risk_count,
      note: 'Score ≥ 45.0',
      accent: FILE_RISK_CATEGORY_COLORS.HIGH.light,
    },
    {
      key: 'MEDIUM',
      label: 'Medium Risk Files',
      value: response.medium_risk_count,
      note: 'Score 22.0–44.9',
      accent: FILE_RISK_CATEGORY_COLORS.MEDIUM.light,
    },
    {
      key: 'LOW',
      label: 'Low Risk Files',
      value: response.low_risk_count,
      note: 'Score < 22.0',
      accent: FILE_RISK_CATEGORY_COLORS.LOW.light,
    },
  ];

  if (showUnavailable) {
    cards.push({
      key: 'UNAVAILABLE',
      label: 'Unavailable Files',
      value: response.unavailable_count,
      note: 'Insufficient metrics / docs',
      accent: FILE_RISK_CATEGORY_COLORS.UNAVAILABLE.light,
    });
  }

  return (
    <section aria-label="File risk summary">
      <div
        className={`grid grid-cols-1 gap-4 sm:grid-cols-2 ${
          showUnavailable ? 'xl:grid-cols-5' : 'xl:grid-cols-4'
        }`}
      >
        {cards.map((card) => {
          const isSelected = activeCategory === card.key;
          return (
            <button
              key={card.key}
              type="button"
              onClick={() => onSelectCategory?.(card.key)}
              aria-pressed={isSelected}
              className={`cursor-pointer border p-5 text-left transition-colors ${
                isSelected
                  ? 'border-[#C65E3D] bg-[#EAE7DC]/75'
                  : 'border-[#D8D4C8] bg-[#F3F1E8] hover:border-[#191A17]/40'
              }`}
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
            </button>
          );
        })}
      </div>
    </section>
  );
}
