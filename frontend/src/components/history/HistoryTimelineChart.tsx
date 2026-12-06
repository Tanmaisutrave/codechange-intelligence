import { useState } from 'react';
import type { AnalysisHistoryRecord } from '../../data/analysisHistoryData';

interface HistoryTimelineChartProps {
  records: AnalysisHistoryRecord[];
  selectedId: string;
  onSelectRecord: (id: string) => void;
}

export function HistoryTimelineChart({
  records,
  selectedId,
  onSelectRecord,
}: HistoryTimelineChartProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  // Order chronologically left -> right
  const chronological = [...records].sort((a, b) => a.timestampMs - b.timestampMs);

  const width = 760;
  const height = 190;
  const pad = { top: 20, right: 24, bottom: 32, left: 36 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const coords = chronological.map((item, idx) => {
    const x =
      chronological.length > 1
        ? pad.left + (idx / (chronological.length - 1)) * plotW
        : pad.left + plotW / 2;
    const y = pad.top + plotH - (item.riskScore / 100) * plotH;
    return { ...item, x, y };
  });

  const activeHover = hoveredIdx !== null ? coords[hoveredIdx] : null;

  return (
    <section
      aria-label="Historical risk timeline"
      className="obsidian-grid-bg border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-3.5">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Risk Evolution Timeline
          </span>
          <h2 className="mt-0.5 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
            Score Trajectory Across Analyses
          </h2>
        </div>

        <span className="border border-[#31322C] bg-[#232420] px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] text-[#D8D4C8]">
          {activeHover
            ? `${activeHover.id} · ${activeHover.repositoryName} (${activeHover.riskScore}/100)`
            : 'Click any node to inspect run'}
        </span>
      </div>

      <div className="mt-4 overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-48 min-w-[520px] w-full"
          role="img"
          aria-label="Chronological risk score trend across historical analyses"
        >
          {[0, 40, 70, 100].map((tick) => {
            const y = pad.top + plotH - (tick / 100) * plotH;
            return (
              <g key={tick}>
                <line
                  x1={pad.left}
                  y1={y}
                  x2={width - pad.right}
                  y2={y}
                  stroke={tick === 70 ? '#D95749' : '#31322C'}
                  strokeOpacity={tick === 70 ? 0.5 : 1}
                  strokeWidth="0.8"
                  strokeDasharray={tick === 0 ? undefined : '3 3'}
                />
                <text
                  x={pad.left - 8}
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

          {coords.length > 1 && (
            <polyline
              fill="none"
              stroke="#C65E3D"
              strokeWidth="1.8"
              points={coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')}
            />
          )}

          {coords.map((pt, idx) => {
            const isSelected = pt.id === selectedId;
            const isHovered = hoveredIdx === idx;
            const dotColor =
              pt.riskScore >= 70
                ? '#D95749'
                : pt.riskScore >= 40
                  ? '#D99442'
                  : '#72947B';

            return (
              <g
                key={pt.id}
                role="button"
                tabIndex={0}
                aria-label={`${pt.id}, ${pt.repositoryName}, risk score ${pt.riskScore}`}
                onClick={() => onSelectRecord(pt.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectRecord(pt.id);
                  }
                }}
                onMouseEnter={() => setHoveredIdx(idx)}
                onMouseLeave={() => setHoveredIdx(null)}
                className="cursor-pointer focus:outline-none"
              >
                <circle cx={pt.x} cy={pt.y} r="13" fill="transparent" />
                {isSelected && (
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r="8"
                    fill="none"
                    stroke="#C65E3D"
                    strokeWidth="1.2"
                  />
                )}
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isSelected || isHovered ? 4.8 : 3.5}
                  fill="#1B1C19"
                  stroke={dotColor}
                  strokeWidth="2"
                />
                <text
                  x={pt.x}
                  y={height - 10}
                  textAnchor="middle"
                  fill={isSelected ? '#F3F1E8' : '#77766F'}
                  fontSize="8.5"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {pt.commitHash}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
