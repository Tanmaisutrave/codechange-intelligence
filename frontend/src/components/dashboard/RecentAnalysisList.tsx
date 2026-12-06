import { ArrowRight, GitCommit } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  RISK_TIER_COLORS,
  type RecentAnalysisRecord,
} from '../../data/dashboardData';

interface RecentAnalysisListProps {
  analyses: RecentAnalysisRecord[];
}

export function RecentAnalysisList({ analyses }: RecentAnalysisListProps) {
  return (
    <section
      aria-label="Recent analysis activity"
      className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div>
        <div className="flex items-center justify-between gap-2 border-b border-[#D8D4C8] pb-4">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
              Commit Feed
            </span>
            <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
              Recent Analysis Activity
            </h2>
          </div>

          <Link
            to="/app/commits"
            className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] text-[#C65E3D] uppercase transition-colors hover:text-[#A94C31]"
          >
            <span>View All</span>
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        <div className="mt-3 divide-y divide-[#D8D4C8]">
          {analyses.map((item) => {
            const color = RISK_TIER_COLORS[item.riskLevel];
            return (
              <div key={item.id} className="py-4 first:pt-3 last:pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <GitCommit className="h-3.5 w-3.5 text-[#C65E3D]" />
                    <Link
                      to={`/app/commits?commit=${encodeURIComponent(item.commitHash)}`}
                      className="font-[var(--font-mono-code)] text-[12px] font-medium text-[#C65E3D] hover:underline"
                    >
                      {item.commitHash}
                    </Link>
                    <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                      {item.author} · {item.timestamp}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className="font-[var(--font-mono-label)] text-[11px] font-medium"
                      style={{ color }}
                    >
                      {item.riskScore}/100
                    </span>
                    <span
                      className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                      style={{
                        color,
                        borderColor: `${color}66`,
                        backgroundColor: `${color}14`,
                      }}
                    >
                      {item.riskLevel}
                    </span>
                  </div>
                </div>

                <p className="mt-1.5 text-[13.5px] leading-snug text-[#191A17]">
                  {item.message}
                </p>

                <p className="mt-1 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                  {item.filesChanged} files changed
                </p>
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-4 border-t border-[#D8D4C8] pt-3 font-[var(--font-mono-label)] text-[10px] tracking-[0.08em] text-[#77766F] uppercase">
        Simulated commit log · Click View All for Commit Intelligence
      </div>
    </section>
  );
}
