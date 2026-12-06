import { ArrowRight, FileCode2, GitCommit, Network, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import type { FileRiskRecord } from '../../data/fileRiskData';

interface FileDetailPanelProps {
  file: FileRiskRecord | null;
}

export function FileDetailPanel({ file }: FileDetailPanelProps) {
  if (!file) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        Select a file row to inspect risk factors, change history, and testing focus.
      </div>
    );
  }

  const tierColor = RISK_TIER_COLORS[file.riskTier];

  const renderTrendSparkline = () => {
    const pts = file.changeTrend;
    if (pts.length < 2) return null;
    const min = Math.min(...pts, 0);
    const max = Math.max(...pts, 100);
    const span = max - min || 1;
    const w = 140;
    const h = 32;

    const coords = pts
      .map((v, i) => {
        const x = (i / (pts.length - 1)) * w;
        const y = h - ((v - min) / span) * (h - 6) - 3;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');

    return (
      <svg viewBox={`0 0 ${w} ${h}`} className="h-8 w-36" aria-hidden="true">
        <polyline
          fill="none"
          stroke={tierColor}
          strokeWidth="1.75"
          points={coords}
        />
      </svg>
    );
  };

  return (
    <aside
      aria-label="File risk details"
      className="space-y-5 border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6"
    >
      {/* Header */}
      <div className="border-b border-[#31322C] pb-4">
        <div className="flex items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Module Risk Brief
          </span>
          <span
            className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
            style={{
              color: tierColor,
              borderColor: `${tierColor}66`,
              backgroundColor: `${tierColor}14`,
            }}
          >
            {file.riskTier}
          </span>
        </div>

        <div className="mt-2.5 flex items-start gap-2">
          <FileCode2
            className="mt-0.5 h-4 w-4 shrink-0"
            style={{ color: tierColor }}
          />
          <p className="break-all font-[var(--font-mono-code)] text-[13.5px] font-medium text-[#F3F1E8]">
            {file.filePath}
          </p>
        </div>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <p className="font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
            {file.repoId} · {file.fileType} · Modified {file.lastModified}
          </p>
          <Link
            to={`/app/dependencies?file=${encodeURIComponent(file.filePath)}`}
            className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:underline"
          >
            <Network className="h-3 w-3" />
            <span>Dependency Graph</span>
          </Link>
        </div>
      </div>

      {/* Score & Change Trend */}
      <div className="grid grid-cols-2 gap-3 border-b border-[#31322C] pb-4">
        <div className="border border-[#31322C] bg-[#232420] p-3">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            Simulated Risk
          </span>
          <div className="mt-1 flex items-baseline gap-1">
            <span
              className="font-[var(--font-serif)] text-4xl leading-none"
              style={{ color: tierColor }}
            >
              {file.riskScore}
            </span>
            <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
              /100
            </span>
          </div>
        </div>

        <div className="border border-[#31322C] bg-[#232420] p-3">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            30d Churn Trend
          </span>
          <div className="mt-1 flex items-center justify-between gap-2">
            <span className="font-[var(--font-mono-label)] text-[12px] text-[#F3F1E8]">
              {file.churn30d} edits
            </span>
          </div>
          <div className="mt-1">{renderTrendSparkline()}</div>
        </div>
      </div>

      {/* Risk Explanation */}
      <div>
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Why This File Scored {file.riskScore}
        </span>
        <p className="mt-1.5 text-[13px] leading-relaxed text-[#D8D4C8]">
          {file.explanation}
        </p>
      </div>

      {/* Risk Factor Breakdown */}
      <div className="border-t border-[#31322C] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Risk Factor Breakdown
        </span>
        <div className="mt-3 space-y-2.5">
          {file.riskFactors.map((factor) => {
            const isPositive = factor.impact >= 0;
            const barWidth = Math.min(Math.abs(factor.impact) * 240, 100);
            const barColor = isPositive ? '#C65E3D' : '#72947B';
            return (
              <div key={factor.label}>
                <div className="flex items-center justify-between font-[var(--font-mono-label)] text-[10.5px]">
                  <span className="text-[#F3F1E8]">{factor.label}</span>
                  <span style={{ color: barColor }}>
                    {isPositive ? `+${factor.impact.toFixed(2)}` : factor.impact.toFixed(2)}
                  </span>
                </div>
                <div className="mt-1 h-1.5 w-full bg-[#2B2C27]">
                  <div
                    className="h-full"
                    style={{ width: `${barWidth}%`, backgroundColor: barColor }}
                  />
                </div>
                <p className="mt-1 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                  {factor.detail}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Related Commits */}
      <div className="border-t border-[#31322C] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Related Commits
        </span>
        <div className="mt-2.5 space-y-2">
          {file.relatedCommits.map((commit) => (
            <Link
              key={commit.hash}
              to={`/app/commits?commit=${commit.hash}`}
              className="flex items-center justify-between gap-2 border border-[#31322C] bg-[#161714] px-3 py-2 transition-colors hover:border-[#C65E3D]"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 font-[var(--font-mono-code)] text-[11px] text-[#C65E3D]">
                  <GitCommit className="h-3 w-3 shrink-0" />
                  <span>{commit.hash}</span>
                  <span className="font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                    · {commit.date}
                  </span>
                </div>
                <p className="mt-0.5 truncate text-[12px] text-[#D8D4C8]">
                  {commit.message}
                </p>
              </div>
              <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#77766F]" />
            </Link>
          ))}
        </div>
      </div>

      {/* Recommended Testing Areas */}
      <div className="border-t border-[#31322C] pt-4">
        <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D99442] uppercase">
          <ShieldAlert className="h-3.5 w-3.5" />
          <span>Recommended Testing Areas</span>
        </span>
        <ul className="mt-2 space-y-1.5 text-[12.5px] text-[#D8D4C8]">
          {file.recommendedTests.map((test) => (
            <li key={test} className="flex items-start gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#C65E3D]" />
              <span>{test}</span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
