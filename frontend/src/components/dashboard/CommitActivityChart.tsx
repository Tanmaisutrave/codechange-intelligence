import { useState } from 'react';
import type { TimeSeriesPoint } from '../../data/dashboardData';

interface CommitActivityChartProps {
  series: TimeSeriesPoint[];
}

export function CommitActivityChart({ series }: CommitActivityChartProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const width = 420;
  const height = 185;
  const padLeft = 34;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 28;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const maxCommits = Math.max(...series.map((d) => d.commits), 10);
  const yCeiling = Math.ceil(maxCommits / 10) * 10 || 10;
  const yTicks = [0, Math.round(yCeiling / 2), yCeiling];

  const slotW = chartW / series.length;
  const barW = Math.min(28, slotW * 0.56);

  const activePoint = hoveredIdx !== null ? series[hoveredIdx] : null;

  return (
    <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-3">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Commit Volume
          </span>
          <h3 className="mt-0.5 font-[var(--font-serif)] text-xl text-[#191A17]">
            Commit Activity Over Time
          </h3>
        </div>

        <span className="min-h-[24px] border border-[#D8D4C8] bg-[#EAE7DC]/70 px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#191A17]">
          {activePoint
            ? `${activePoint.label}: ${activePoint.commits} commits · Avg ${activePoint.avgRisk}`
            : 'Hover bar to inspect'}
        </span>
      </div>

      <div className="mt-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-48 w-full"
          role="img"
          aria-label="Bar chart showing commit counts over the selected period"
        >
          {/* Horizontal Grid Lines & Y-Axis Ticks */}
          {yTicks.map((tick) => {
            const y = padTop + chartH - (tick / yCeiling) * chartH;
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke="#D8D4C8"
                  strokeWidth="0.8"
                  strokeDasharray={tick === 0 ? undefined : '3 3'}
                />
                <text
                  x={padLeft - 6}
                  y={y + 3}
                  textAnchor="end"
                  fill="#77766F"
                  fontSize="9"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {tick}
                </text>
              </g>
            );
          })}

          {/* Bars */}
          {series.map((point, idx) => {
            const barH = (point.commits / yCeiling) * chartH;
            const x = padLeft + idx * slotW + (slotW - barW) / 2;
            const y = padTop + chartH - barH;
            const isHovered = hoveredIdx === idx;
            const barColor =
              point.avgRisk >= 70
                ? '#D95749'
                : point.avgRisk >= 50
                  ? '#C65E3D'
                  : '#72947B';

            return (
              <g
                key={point.label}
                tabIndex={0}
                role="button"
                aria-label={`${point.label}: ${point.commits} commits, average risk ${point.avgRisk}`}
                onMouseEnter={() => setHoveredIdx(idx)}
                onMouseLeave={() => setHoveredIdx(null)}
                onFocus={() => setHoveredIdx(idx)}
                onBlur={() => setHoveredIdx(null)}
                className="cursor-pointer focus:outline-none"
              >
                <rect
                  x={padLeft + idx * slotW}
                  y={padTop}
                  width={slotW}
                  height={chartH}
                  fill="transparent"
                />
                <rect
                  x={x}
                  y={y}
                  width={barW}
                  height={Math.max(2, barH)}
                  fill={barColor}
                  fillOpacity={isHovered ? 1 : 0.82}
                />
                {isHovered && (
                  <text
                    x={x + barW / 2}
                    y={y - 5}
                    textAnchor="middle"
                    fill="#191A17"
                    fontSize="9.5"
                    fontWeight="600"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {point.commits}
                  </text>
                )}
                <text
                  x={padLeft + idx * slotW + slotW / 2}
                  y={height - 8}
                  textAnchor="middle"
                  fill={isHovered ? '#191A17' : '#77766F'}
                  fontSize="9"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {point.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
