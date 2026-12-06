import { useState } from 'react';
import type { TimeSeriesPoint } from '../../data/dashboardData';

interface RiskTrendChartProps {
  series: TimeSeriesPoint[];
}

export function RiskTrendChart({ series }: RiskTrendChartProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const width = 420;
  const height = 185;
  const padLeft = 34;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 28;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const yTicks = [0, 40, 70, 100];

  const coords = series.map((point, idx) => {
    const x =
      series.length > 1
        ? padLeft + (idx / (series.length - 1)) * chartW
        : padLeft + chartW / 2;
    const y = padTop + chartH - (point.avgRisk / 100) * chartH;
    return { ...point, x, y };
  });

  const polylinePoints = coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const areaPoints =
    coords.length > 0
      ? `${coords[0].x.toFixed(1)},${(padTop + chartH).toFixed(1)} ${polylinePoints} ${coords[coords.length - 1].x.toFixed(1)},${(padTop + chartH).toFixed(1)}`
      : '';

  const activePoint = hoveredIdx !== null ? coords[hoveredIdx] : null;

  return (
    <div className="obsidian-grid-bg border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-3">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
            Average Risk Trajectory
          </span>
          <h3 className="mt-0.5 font-[var(--font-serif)] text-xl text-[#F3F1E8]">
            Risk Score Trend (0–100)
          </h3>
        </div>

        <span className="min-h-[24px] border border-[#31322C] bg-[#232420] px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#F3F1E8]">
          {activePoint
            ? `${activePoint.label}: ${activePoint.avgRisk}/100 · ${activePoint.commits} commits`
            : 'Hover point to inspect'}
        </span>
      </div>

      <div className="mt-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-48 w-full"
          role="img"
          aria-label="Line chart showing average defect risk score over time"
        >
          {/* Reference Grid Lines (0, 40 Medium, 70 High, 100) */}
          {yTicks.map((tick) => {
            const y = padTop + chartH - (tick / 100) * chartH;
            const lineColor =
              tick === 70 ? '#D95749' : tick === 40 ? '#D99442' : '#31322C';
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke={lineColor}
                  strokeOpacity={tick === 70 || tick === 40 ? 0.55 : 1}
                  strokeWidth="0.8"
                  strokeDasharray={tick === 0 ? undefined : '3 3'}
                />
                <text
                  x={padLeft - 6}
                  y={y + 3}
                  textAnchor="end"
                  fill={tick === 70 ? '#D95749' : '#77766F'}
                  fontSize="9"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {tick}
                </text>
              </g>
            );
          })}

          {/* Subtle Area Fill */}
          {areaPoints && (
            <polygon points={areaPoints} fill="#C65E3D" fillOpacity="0.12" />
          )}

          {/* Trend Line */}
          <polyline
            fill="none"
            stroke="#C65E3D"
            strokeWidth="2"
            points={polylinePoints}
          />

          {/* Interactive Points */}
          {coords.map((point, idx) => {
            const isHovered = hoveredIdx === idx;
            const dotColor =
              point.avgRisk >= 70
                ? '#D95749'
                : point.avgRisk >= 40
                  ? '#D99442'
                  : '#72947B';

            return (
              <g
                key={point.label}
                tabIndex={0}
                role="button"
                aria-label={`${point.label}: average risk ${point.avgRisk} across ${point.commits} commits`}
                onMouseEnter={() => setHoveredIdx(idx)}
                onMouseLeave={() => setHoveredIdx(null)}
                onFocus={() => setHoveredIdx(idx)}
                onBlur={() => setHoveredIdx(null)}
                className="cursor-pointer focus:outline-none"
              >
                {isHovered && (
                  <line
                    x1={point.x}
                    y1={padTop}
                    x2={point.x}
                    y2={padTop + chartH}
                    stroke="#77766F"
                    strokeWidth="0.8"
                    strokeDasharray="2 2"
                  />
                )}
                <circle cx={point.x} cy={point.y} r="12" fill="transparent" />
                <circle
                  cx={point.x}
                  cy={point.y}
                  r={isHovered ? 4.5 : 3.2}
                  fill="#1B1C19"
                  stroke={dotColor}
                  strokeWidth="2"
                />
                {isHovered && (
                  <text
                    x={point.x}
                    y={point.y - 9}
                    textAnchor="middle"
                    fill="#F3F1E8"
                    fontSize="9.5"
                    fontWeight="600"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {point.avgRisk}
                  </text>
                )}
                <text
                  x={point.x}
                  y={height - 8}
                  textAnchor="middle"
                  fill={isHovered ? '#F3F1E8' : '#77766F'}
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
