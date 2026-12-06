import { GitCompareArrows } from 'lucide-react';
import type { AnalysisHistoryRecord } from '../../data/analysisHistoryData';
import { RISK_TIER_COLORS } from '../../data/dashboardData';

interface AnalysisComparePanelProps {
  records: AnalysisHistoryRecord[];
  onClearCompare: () => void;
}

export function AnalysisComparePanel({
  records,
  onClearCompare,
}: AnalysisComparePanelProps) {
  if (records.length < 2) {
    return (
      <section
        aria-label="Compare analyses"
        className="border border-dashed border-[#D8D4C8] bg-[#EAE7DC]/45 p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <GitCompareArrows className="h-4 w-4 text-[#C65E3D]" />
            <p className="text-[13.5px] text-[#191A17]">
              Select two records using the <strong className="font-medium">Compare</strong> checkboxes in the ledger above to compare risk score, file counts, and distribution side-by-side.
            </p>
          </div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            {records.length}/2 selected
          </span>
        </div>
      </section>
    );
  }

  const [first, second] = records;
  const scoreDelta = first.riskScore - second.riskScore;
  const highRiskDelta = first.highRiskFileCount - second.highRiskFileCount;

  return (
    <section
      aria-label="Analysis comparison"
      className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] pb-4">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Side-by-Side Comparison (Illustrative Demo Data)
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
            {first.id} vs. {second.id}
          </h2>
        </div>

        <button
          type="button"
          onClick={onClearCompare}
          className="cursor-pointer border border-[#31322C] bg-[#232420] px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#D8D4C8] uppercase hover:border-[#C65E3D]"
        >
          Clear Comparison
        </button>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
        {[first, second].map((rec) => {
          const tierColor = RISK_TIER_COLORS[rec.riskTier];
          return (
            <div
              key={rec.id}
              className="border border-[#31322C] bg-[#141512] p-4"
            >
              <div className="flex items-center justify-between">
                <span className="font-[var(--font-mono-code)] text-[12px] text-[#C65E3D]">
                  {rec.id} · {rec.commitHash}
                </span>
                <span
                  className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                  style={{ color: tierColor, borderColor: `${tierColor}66` }}
                >
                  {rec.riskTier}
                </span>
              </div>

              <p className="mt-1.5 font-[var(--font-mono-code)] text-[13px] text-[#F3F1E8]">
                {rec.repositoryName} ({rec.branch})
              </p>

              <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-[#2C2D28] pt-3 font-[var(--font-mono-label)] text-[10.5px]">
                <div>
                  <dt className="text-[9px] text-[#77766F] uppercase">Score</dt>
                  <dd
                    className="mt-0.5 font-[var(--font-serif)] text-2xl leading-none"
                    style={{ color: tierColor }}
                  >
                    {rec.riskScore}
                  </dd>
                </div>
                <div>
                  <dt className="text-[9px] text-[#77766F] uppercase">
                    High-Risk
                  </dt>
                  <dd className="mt-1 text-[#F3F1E8]">
                    {rec.highRiskFileCount} files
                  </dd>
                </div>
                <div>
                  <dt className="text-[9px] text-[#77766F] uppercase">Analyzed</dt>
                  <dd className="mt-1 text-[#F3F1E8]">
                    {rec.filesAnalyzed} files
                  </dd>
                </div>
              </dl>

              <div className="mt-3 border-t border-[#2C2D28] pt-2.5 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
                Dist: {rec.riskDistribution.critical}C · {rec.riskDistribution.high}H ·{' '}
                {rec.riskDistribution.medium}M · {rec.riskDistribution.low}L
              </div>
            </div>
          );
        })}

        {/* Delta Summary */}
        <div className="flex flex-col justify-between border border-[#31322C] bg-[#232420] p-4">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
              Comparative Delta
            </span>
            <p className="mt-2 font-[var(--font-serif)] text-3xl text-[#F3F1E8]">
              {scoreDelta > 0 ? `+${scoreDelta}` : scoreDelta} pts
            </p>
            <p className="mt-1 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
              Risk tier shift: {second.riskTier} → {first.riskTier}
            </p>
          </div>

          <div className="mt-4 space-y-1.5 border-t border-[#31322C] pt-3 font-[var(--font-mono-label)] text-[11px] text-[#D8D4C8]">
            <p>
              High-risk files delta:{' '}
              <span className="text-[#C65E3D]">
                {highRiskDelta > 0 ? `+${highRiskDelta}` : highRiskDelta}
              </span>
            </p>
            <p>
              Files analyzed delta:{' '}
              <span>
                {first.filesAnalyzed - second.filesAnalyzed > 0
                  ? `+${first.filesAnalyzed - second.filesAnalyzed}`
                  : first.filesAnalyzed - second.filesAnalyzed}
              </span>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
