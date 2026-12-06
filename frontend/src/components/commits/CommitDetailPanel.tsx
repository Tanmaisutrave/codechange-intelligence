import { ArrowRight, GitBranch, ShieldAlert, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { CommitRecord } from '../../data/commitData';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { CodeDiffViewer } from './CodeDiffViewer';

interface CommitDetailPanelProps {
  commit: CommitRecord | null;
}

export function CommitDetailPanel({ commit }: CommitDetailPanelProps) {
  if (!commit) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        Select a commit to inspect risk rationale and code diffs.
      </div>
    );
  }

  const tierColor = RISK_TIER_COLORS[commit.riskTier];

  return (
    <section
      aria-label="Commit details"
      className="space-y-6 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      {/* Commit Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] pb-5 sm:flex-row sm:items-start">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            <span className="font-[var(--font-mono-code)] font-medium text-[#C65E3D]">
              {commit.shortHash}
            </span>
            <span>·</span>
            <span>{commit.repoId}</span>
            <span>·</span>
            <span className="inline-flex items-center gap-1">
              <GitBranch className="h-3 w-3 text-[#C65E3D]" />
              {commit.branch}
            </span>
          </div>

          <h2 className="mt-2 font-[var(--font-serif)] text-2xl leading-snug text-[#191A17] sm:text-3xl">
            {commit.fullMessage}
          </h2>

          <p className="mt-2 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
            Author: {commit.author} · {commit.dateLabel} · {commit.filesChanged} files
            changed (
            <span className="text-[#72947B]">+{commit.additions}</span> /{' '}
            <span className="text-[#D95749]">−{commit.deletions}</span>)
          </p>
        </div>

        <div className="shrink-0 border border-[#31322C] bg-[#1B1C19] px-4 py-3 text-[#F3F1E8]">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
            Simulated Risk
          </span>
          <div className="mt-1 flex items-baseline gap-2">
            <span
              className="font-[var(--font-serif)] text-3xl leading-none"
              style={{ color: tierColor }}
            >
              {commit.riskScore}
            </span>
            <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              /100
            </span>
            <span
              className="ml-1 border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
              style={{
                color: tierColor,
                borderColor: `${tierColor}66`,
              }}
            >
              {commit.riskTier}
            </span>
          </div>
        </div>
      </div>

      {/* Risk Explanation & Recommended Testing Areas */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4 flex flex-col justify-between">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
              Risk Explanation (Simulated)
            </span>
            <p className="mt-2 text-[13.5px] leading-relaxed text-[#191A17]">
              {commit.riskExplanation}
            </p>
          </div>
          <div className="mt-3 border-t border-[#D8D4C8] pt-2.5">
            <Link
              to={`/app/model-insights?commit=${encodeURIComponent(commit.shortHash)}`}
              className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:text-[#A94C31]"
            >
              <Sparkles className="h-3 w-3" />
              <span>Explain with SHAP</span>
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4">
          <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
            <ShieldAlert className="h-3.5 w-3.5 text-[#D99442]" />
            <span>Recommended Testing Areas</span>
          </span>
          <ul className="mt-2 space-y-1.5 text-[13px] text-[#191A17]">
            {commit.recommendedTests.map((rec) => (
              <li key={rec} className="flex items-start gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Code Diff Viewer */}
      <CodeDiffViewer files={commit.changedFiles} />
    </section>
  );
}
