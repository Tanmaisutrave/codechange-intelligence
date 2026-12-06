import type { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  label: string;
  value: string;
  subValue?: string;
  statusText: string;
  statusTone: 'danger' | 'warning' | 'success' | 'neutral';
  footnote: string;
  icon: LucideIcon;
  dark?: boolean;
  progressPercent?: number;
  sparkline?: number[];
}

const TONE_MAP = {
  danger: { color: '#D95749', bg: 'rgba(217, 87, 73, 0.12)', border: 'rgba(217, 87, 73, 0.4)' },
  warning: { color: '#D99442', bg: 'rgba(217, 148, 66, 0.12)', border: 'rgba(217, 148, 66, 0.4)' },
  success: { color: '#72947B', bg: 'rgba(114, 148, 123, 0.12)', border: 'rgba(114, 148, 123, 0.4)' },
  neutral: { color: '#C65E3D', bg: 'rgba(198, 94, 61, 0.12)', border: 'rgba(198, 94, 61, 0.4)' },
};

export function MetricCard({
  label,
  value,
  subValue,
  statusText,
  statusTone,
  footnote,
  icon: Icon,
  dark = false,
  progressPercent,
  sparkline,
}: MetricCardProps) {
  const tone = TONE_MAP[statusTone];

  const renderSparkline = () => {
    if (!sparkline || sparkline.length < 2) return null;
    const min = Math.min(...sparkline);
    const max = Math.max(...sparkline);
    const span = max - min || 1;
    const width = 96;
    const height = 24;

    const points = sparkline
      .map((val, idx) => {
        const x = (idx / (sparkline.length - 1)) * width;
        const y = height - ((val - min) / span) * (height - 4) - 2;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');

    return (
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-6 w-24 shrink-0"
        aria-hidden="true"
      >
        <polyline
          fill="none"
          stroke={tone.color}
          strokeWidth="1.6"
          points={points}
        />
      </svg>
    );
  };

  return (
    <article
      className={`flex flex-col justify-between border p-5 transition-colors ${
        dark
          ? 'obsidian-grid-bg border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]'
          : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17]'
      }`}
    >
      <div>
        <div className="flex items-center justify-between gap-2">
          <span
            className={`font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] uppercase ${
              dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
            }`}
          >
            {label}
          </span>
          <Icon
            className="h-4 w-4 shrink-0"
            style={{ color: tone.color }}
            strokeWidth={1.75}
          />
        </div>

        <div className="mt-4 flex items-end justify-between gap-3">
          <div className="flex items-baseline gap-1">
            <span className="font-[var(--font-serif)] text-[42px] leading-none tracking-[-0.02em]">
              {value}
            </span>
            {subValue && (
              <span
                className={`font-[var(--font-mono-label)] text-[12px] ${
                  dark ? 'text-[#77766F]' : 'text-[#77766F]'
                }`}
              >
                {subValue}
              </span>
            )}
          </div>
          {renderSparkline()}
        </div>

        {typeof progressPercent === 'number' && (
          <div
            className={`mt-3.5 h-1.5 w-full overflow-hidden ${
              dark ? 'bg-[#2B2C27]' : 'bg-[#EAE7DC]'
            }`}
            aria-hidden="true"
          >
            <div
              className="h-full transition-all duration-300"
              style={{
                width: `${Math.max(0, Math.min(100, progressPercent))}%`,
                backgroundColor: tone.color,
              }}
            />
          </div>
        )}
      </div>

      <div
        className={`mt-4 flex items-center justify-between gap-2 border-t pt-3 ${
          dark ? 'border-[#31322C]' : 'border-[#D8D4C8]'
        }`}
      >
        <span
          className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] font-medium uppercase"
          style={{
            color: tone.color,
            borderColor: tone.border,
            backgroundColor: tone.bg,
          }}
        >
          {statusText}
        </span>
        <span
          className={`truncate font-[var(--font-mono-label)] text-[10px] ${
            dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
          }`}
        >
          {footnote}
        </span>
      </div>
    </article>
  );
}
