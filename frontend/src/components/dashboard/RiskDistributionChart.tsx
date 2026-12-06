import { motion, useReducedMotion } from 'framer-motion';
import { useState } from 'react';
import type { RiskDistributionEntry } from '../../data/dashboardData';

interface RiskDistributionChartProps {
  distribution: RiskDistributionEntry[];
  interpretation: string;
  totalCommits: number;
}

export function RiskDistributionChart({
  distribution,
  interpretation,
  totalCommits,
}: RiskDistributionChartProps) {
  const [hoveredTier, setHoveredTier] = useState<string | null>(null);
  const prefersReducedMotion = useReducedMotion();

  const activeEntry =
    distribution.find((item) => item.tier === hoveredTier) ?? null;

  return (
    <section
      aria-label="Risk distribution"
      className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div>
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#D8D4C8] pb-4">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
              Risk Distribution
            </span>
            <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
              Change Severity Breakdown
            </h2>
          </div>

          <span className="border border-[#D8D4C8] bg-[#EAE7DC]/70 px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#191A17]">
            {activeEntry
              ? `${activeEntry.tier}: ${activeEntry.count} (${activeEntry.percentage}%)`
              : `${totalCommits} commits`}
          </span>
        </div>

        {/* Stacked Proportional Distribution Bar */}
        <div className="mt-5">
          <div
            className="flex h-4 w-full overflow-hidden border border-[#D8D4C8] bg-[#EAE7DC]"
            role="img"
            aria-label="Commit risk distribution across Critical, High, Medium, and Low tiers"
          >
            {distribution.map((item) => (
              <div
                key={item.tier}
                onMouseEnter={() => setHoveredTier(item.tier)}
                onMouseLeave={() => setHoveredTier(null)}
                style={{
                  width: `${item.percentage}%`,
                  backgroundColor: item.color,
                  opacity:
                    hoveredTier && hoveredTier !== item.tier ? 0.45 : 1,
                }}
                className="h-full transition-opacity duration-150"
                title={`${item.tier}: ${item.count} commits (${item.percentage}%)`}
              />
            ))}
          </div>
        </div>

        {/* Individual Tier Rows */}
        <div className="mt-5 space-y-3">
          {distribution.map((item, idx) => {
            const isHovered = hoveredTier === item.tier;
            return (
              <button
                key={item.tier}
                type="button"
                onMouseEnter={() => setHoveredTier(item.tier)}
                onMouseLeave={() => setHoveredTier(null)}
                onFocus={() => setHoveredTier(item.tier)}
                onBlur={() => setHoveredTier(null)}
                className={`block w-full cursor-pointer border p-2.5 text-left transition-colors ${
                  isHovered
                    ? 'border-[#191A17] bg-[#EAE7DC]/70'
                    : 'border-transparent bg-transparent hover:bg-[#EAE7DC]/40'
                }`}
              >
                <div className="flex items-center justify-between font-[var(--font-mono-label)] text-[11px]">
                  <span className="inline-flex items-center gap-2 text-[#191A17]">
                    <span
                      className="h-2.5 w-2.5 shrink-0"
                      style={{ backgroundColor: item.color }}
                      aria-hidden="true"
                    />
                    <span className="font-medium">{item.tier}</span>
                  </span>
                  <span className="text-[#77766F]">
                    <strong className="font-medium text-[#191A17]">
                      {item.count}
                    </strong>{' '}
                    · {item.percentage}%
                  </span>
                </div>

                <div className="mt-1.5 h-1.5 w-full bg-[#EAE7DC]">
                  <motion.div
                    initial={prefersReducedMotion ? false : { width: 0 }}
                    animate={{ width: `${item.percentage}%` }}
                    transition={{
                      duration: prefersReducedMotion ? 0 : 0.45,
                      delay: idx * 0.04,
                    }}
                    className="h-full"
                    style={{ backgroundColor: item.color }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Legend & Short Interpretation */}
      <div className="mt-5 border-t border-[#D8D4C8] pt-4">
        <p className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
          Interpretation
        </p>
        <p className="mt-1.5 text-[13px] leading-relaxed text-[#77766F]">
          {interpretation}
        </p>
      </div>
    </section>
  );
}
