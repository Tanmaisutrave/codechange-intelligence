import { ArrowRight, FolderGit2, GitBranch, GitCommit } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { AnalysisHistoryRecord } from '../../data/analysisHistoryData';
import { RISK_TIER_COLORS } from '../../data/dashboardData';

interface HistoryDetailPanelProps {
  record: AnalysisHistoryRecord | null;
}

export function HistoryDetailPanel({ record }: HistoryDetailPanelProps) {
  if (!record) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        Select an analysis record to inspect historical findings.
      </div>
    );
  }

  const tierColor = RISK_TIER_COLORS[record.riskTier];

  return (
    <aside
      aria-label="Selected analysis details"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="border-b border-[#D8D4C8] pb-4">
        <div className="flex items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Analysis Record · {record.id}
          </span>
          <span
            className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
            style={{
              color: tierColor,
              borderColor: `${tierColor}66`,
              backgroundColor: `${tierColor}14`,
            }}
          >
            {record.riskScore}/100 · {record.riskTier}
          </span>
        </div>

        <h3 className="mt-2 font-[var(--font-mono-code)] text-lg font-medium text-[#191A17]">
          {record.repositoryName}
        </h3>

        <div className="mt-2 flex flex-wrap items-center gap-3 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
          <span className="inline-flex items-center gap-1">
            <GitBranch className="h-3 w-3 text-[#C65E3D]" />
            {record.branch}
          </span>
          <span className="inline-flex items-center gap-1 font-[var(--font-mono-code)] text-[#C65E3D]">
            <GitCommit className="h-3 w-3" />
            {record.commitHash}
          </span>
          <span>{record.analysisDate}</span>
        </div>
      </div>

      {/* Quick Cross-Navigation */}
      <div className="grid grid-cols-2 gap-2">
        <Link
          to="/app/repositories"
          className="inline-flex items-center justify-between border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          <span className="inline-flex items-center gap-1.5">
            <FolderGit2 className="h-3.5 w-3.5 text-[#C65E3D]" />
            Repository
          </span>
          <ArrowRight className="h-3 w-3" />
        </Link>

        <Link
          to={`/app/commits?commit=${record.commitHash}`}
          className="inline-flex items-center justify-between border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          <span className="inline-flex items-center gap-1.5">
            <GitCommit className="h-3.5 w-3.5 text-[#C65E3D]" />
            Commit Diff
          </span>
          <ArrowRight className="h-3 w-3" />
        </Link>
      </div>

      {/* High-Risk Files */}
      <div>
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
          Flagged Files ({record.filesAnalyzed} analyzed)
        </span>
        <div className="mt-2 space-y-1.5">
          {record.highRiskFiles.map((filePath) => (
            <Link
              key={filePath}
              to={`/app/files?file=${encodeURIComponent(filePath)}`}
              className="flex items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-3 py-2 font-[var(--font-mono-code)] text-[11.5px] text-[#191A17] hover:border-[#C65E3D]"
            >
              <span className="truncate">{filePath}</span>
              <ArrowRight className="h-3 w-3 shrink-0 text-[#C65E3D]" />
            </Link>
          ))}
        </div>
      </div>

      {/* Main Risk Factors */}
      <div className="border-t border-[#D8D4C8] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
          Main Risk Factors
        </span>
        <ul className="mt-2 space-y-1.5 text-[13px] text-[#191A17]">
          {record.mainRiskFactors.map((factor) => (
            <li key={factor} className="flex items-start gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#C65E3D]" />
              <span>{factor}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* Recommended Steps */}
      <div className="border-t border-[#D8D4C8] pt-4">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
          Recommended Next Steps
        </span>
        <ul className="mt-2 space-y-1.5 text-[13px] text-[#77766F]">
          {record.recommendedSteps.map((step) => (
            <li key={step} className="flex items-start gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#D99442]" />
              <span>{step}</span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
