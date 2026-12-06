import { ArrowDownUp, ArrowRight, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  RISK_TIER_COLORS,
  type HighRiskFileRecord,
  type ReviewStatus,
} from '../../data/dashboardData';

interface HighRiskFilesTableProps {
  files: HighRiskFileRecord[];
}

const REVIEW_BADGE: Record<ReviewStatus, string> = {
  'Needs Review': 'border-[#D95749]/40 bg-[#D95749]/10 text-[#D95749]',
  Queued: 'border-[#D99442]/40 bg-[#D99442]/10 text-[#D99442]',
  Verified: 'border-[#72947B]/40 bg-[#72947B]/10 text-[#72947B]',
};

export function HighRiskFilesTable({ files }: HighRiskFilesTableProps) {
  const [query, setQuery] = useState('');
  const [sortDesc, setSortDesc] = useState(true);

  const visibleFiles = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    const filtered = normalized
      ? files.filter(
          (file) =>
            file.filePath.toLowerCase().includes(normalized) ||
            file.reviewStatus.toLowerCase().includes(normalized) ||
            file.riskLevel.toLowerCase().includes(normalized),
        )
      : files;

    return [...filtered].sort((a, b) =>
      sortDesc ? b.riskScore - a.riskScore : a.riskScore - b.riskScore,
    );
  }, [files, query, sortDesc]);

  return (
    <section
      aria-label="High-risk files"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Header + Controls */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] p-5 sm:flex-row sm:items-center sm:p-6">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Prioritized Modules
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            High-Risk Files
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="relative flex items-center">
            <span className="sr-only">Filter files</span>
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter path or status..."
              className="w-48 rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/45 py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none sm:w-56"
            />
          </label>

          <button
            type="button"
            onClick={() => setSortDesc((prev) => !prev)}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/55 px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <ArrowDownUp className="h-3 w-3" />
            <span>Score {sortDesc ? '↓' : '↑'}</span>
          </button>

          <Link
            to="/app/files"
            className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] text-[#C65E3D] uppercase transition-colors hover:text-[#A94C31]"
          >
            <span>View All</span>
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </div>

      {/* Responsive Horizontally Scrollable Table */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/50 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              <th className="px-5 py-3 font-medium">File Path</th>
              <th className="px-4 py-3 font-medium">Risk Score</th>
              <th className="px-4 py-3 font-medium">Risk Level</th>
              <th className="px-4 py-3 font-medium">Changes</th>
              <th className="px-4 py-3 font-medium">Last Modified</th>
              <th className="px-5 py-3 text-right font-medium">Review Status</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#D8D4C8] text-[13px]">
            {visibleFiles.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="px-5 py-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]"
                >
                  No files match &ldquo;{query}&rdquo;.
                </td>
              </tr>
            ) : (
              visibleFiles.map((file) => {
                const color = RISK_TIER_COLORS[file.riskLevel];
                return (
                  <tr
                    key={file.id}
                    className="transition-colors hover:bg-[#EAE7DC]/35"
                  >
                    <td className="px-5 py-3.5 font-[var(--font-mono-code)] text-[12px] font-medium text-[#191A17]">
                      <Link
                        to={`/app/files?file=${encodeURIComponent(file.filePath)}`}
                        className="transition-colors hover:text-[#C65E3D] hover:underline"
                      >
                        {file.filePath}
                      </Link>
                    </td>

                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <span
                          className="w-7 font-[var(--font-mono-label)] text-[12px] font-medium"
                          style={{ color }}
                        >
                          {file.riskScore}
                        </span>
                        <div className="h-1.5 w-20 bg-[#EAE7DC]">
                          <div
                            className="h-full"
                            style={{
                              width: `${file.riskScore}%`,
                              backgroundColor: color,
                            }}
                          />
                        </div>
                      </div>
                    </td>

                    <td className="px-4 py-3.5">
                      <span
                        className="inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase"
                        style={{
                          color,
                          borderColor: `${color}66`,
                          backgroundColor: `${color}14`,
                        }}
                      >
                        {file.riskLevel}
                      </span>
                    </td>

                    <td className="px-4 py-3.5 font-[var(--font-mono-label)] text-[11.5px] text-[#77766F]">
                      {file.changes} edits
                    </td>

                    <td className="px-4 py-3.5 font-[var(--font-mono-label)] text-[11.5px] text-[#77766F]">
                      {file.lastModified}
                    </td>

                    <td className="px-5 py-3.5 text-right">
                      <span
                        className={`inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase ${REVIEW_BADGE[file.reviewStatus]}`}
                      >
                        {file.reviewStatus}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
