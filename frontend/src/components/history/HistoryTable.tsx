import { CheckSquare, Search, Square } from 'lucide-react';
import type { AnalysisHistoryRecord } from '../../data/analysisHistoryData';
import { RISK_TIER_COLORS, type RiskTier } from '../../data/dashboardData';

interface HistoryTableProps {
  records: AnalysisHistoryRecord[];
  selectedId: string;
  onSelectRecord: (id: string) => void;
  compareIds: string[];
  onToggleCompare: (id: string) => void;
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  repoFilter: string;
  onChangeRepoFilter: (value: string) => void;
  tierFilter: 'All' | RiskTier;
  onChangeTierFilter: (value: 'All' | RiskTier) => void;
  statusFilter: 'All' | AnalysisHistoryRecord['status'];
  onChangeStatusFilter: (value: 'All' | AnalysisHistoryRecord['status']) => void;
  sortBy: 'date' | 'risk';
  onChangeSortBy: (value: 'date' | 'risk') => void;
  repoOptions: Array<{ id: string; name: string }>;
}

const TIERS: Array<'All' | RiskTier> = ['All', 'Critical', 'High', 'Medium', 'Low'];

export function HistoryTable({
  records,
  selectedId,
  onSelectRecord,
  compareIds,
  onToggleCompare,
  searchQuery,
  onChangeSearch,
  repoFilter,
  onChangeRepoFilter,
  tierFilter,
  onChangeTierFilter,
  statusFilter,
  onChangeStatusFilter,
  sortBy,
  onChangeSortBy,
  repoOptions,
}: HistoryTableProps) {
  return (
    <section
      aria-label="Analysis history records"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Toolbar */}
      <div className="space-y-3 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Evaluation Ledger ({records.length})
          </span>

          <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px]">
            <span className="text-[#77766F]">Sort:</span>
            <button
              type="button"
              onClick={() => onChangeSortBy('date')}
              className={`cursor-pointer border px-2 py-0.5 ${
                sortBy === 'date'
                  ? 'border-[#191A17] bg-[#1B1C19] text-[#F3F1E8]'
                  : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#77766F] hover:text-[#191A17]'
              }`}
            >
              Date
            </button>
            <button
              type="button"
              onClick={() => onChangeSortBy('risk')}
              className={`cursor-pointer border px-2 py-0.5 ${
                sortBy === 'risk'
                  ? 'border-[#191A17] bg-[#1B1C19] text-[#F3F1E8]'
                  : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#77766F] hover:text-[#191A17]'
              }`}
            >
              Risk Score
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-12">
          <label className="relative flex items-center md:col-span-5">
            <span className="sr-only">Search by repository, commit, or analysis ID</span>
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onChangeSearch(e.target.value)}
              placeholder="Search ID, repo, or commit..."
              className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
            />
          </label>

          <select
            value={repoFilter}
            onChange={(e) => onChangeRepoFilter(e.target.value)}
            aria-label="Filter history by repository"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-3"
          >
            <option value="all">All repositories</option>
            {repoOptions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>

          <select
            value={tierFilter}
            onChange={(e) => onChangeTierFilter(e.target.value as 'All' | RiskTier)}
            aria-label="Filter history by risk tier"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-2"
          >
            {TIERS.map((t) => (
              <option key={t} value={t}>
                {t === 'All' ? 'All tiers' : t}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) =>
              onChangeStatusFilter(
                e.target.value as 'All' | AnalysisHistoryRecord['status'],
              )
            }
            aria-label="Filter history by status"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-2"
          >
            <option value="All">All status</option>
            <option value="Flagged (Demo)">Flagged</option>
            <option value="Completed (Demo)">Completed</option>
          </select>
        </div>
      </div>

      {/* Scrollable Table */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[780px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/45 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              <th className="px-3 py-3 text-center font-medium">Compare</th>
              <th className="px-3 py-3 font-medium">Analysis ID</th>
              <th className="px-3 py-3 font-medium">Repository</th>
              <th className="px-3 py-3 font-medium">Branch</th>
              <th className="px-3 py-3 font-medium">Commit</th>
              <th className="px-3 py-3 font-medium">Date</th>
              <th className="px-3 py-3 font-medium">Files</th>
              <th className="px-3 py-3 font-medium">Risk</th>
              <th className="px-4 py-3 text-right font-medium">Status</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#D8D4C8] text-[12.5px]">
            {records.length === 0 ? (
              <tr>
                <td
                  colSpan={9}
                  className="px-5 py-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]"
                >
                  No historical analyses match the current filters.
                </td>
              </tr>
            ) : (
              records.map((rec) => {
                const isSelected = rec.id === selectedId;
                const isCompared = compareIds.includes(rec.id);
                const color = RISK_TIER_COLORS[rec.riskTier];
                const isFlagged = rec.status.includes('Flagged');

                return (
                  <tr
                    key={rec.id}
                    onClick={() => onSelectRecord(rec.id)}
                    className={`cursor-pointer border-l-2 transition-colors ${
                      isSelected
                        ? 'border-l-[#C65E3D] bg-[#EAE7DC]/80'
                        : 'border-l-transparent hover:bg-[#EAE7DC]/35'
                    }`}
                  >
                    <td
                      className="px-3 py-3 text-center"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        type="button"
                        onClick={() => onToggleCompare(rec.id)}
                        aria-pressed={isCompared}
                        aria-label={`Select ${rec.id} for comparison`}
                        className="inline-flex cursor-pointer items-center justify-center text-[#77766F] hover:text-[#C65E3D]"
                      >
                        {isCompared ? (
                          <CheckSquare className="h-4 w-4 text-[#C65E3D]" />
                        ) : (
                          <Square className="h-4 w-4" />
                        )}
                      </button>
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-code)] text-[11.5px] font-medium text-[#191A17]">
                      {rec.id}
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-code)] text-[11.5px] text-[#191A17]">
                      {rec.repositoryName}
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-code)] text-[11px] text-[#77766F]">
                      {rec.branch}
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-code)] text-[11.5px] text-[#C65E3D]">
                      {rec.commitHash}
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      {rec.analysisDate}
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
                      {rec.filesAnalyzed}
                    </td>

                    <td className="px-3 py-3">
                      <span
                        className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] font-medium"
                        style={{ color }}
                      >
                        <span>{rec.riskScore}</span>
                        <span className="text-[9.5px] uppercase">
                          · {rec.riskTier}
                        </span>
                      </span>
                    </td>

                    <td className="px-4 py-3 text-right">
                      <span
                        className={`inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase ${
                          isFlagged
                            ? 'border-[#D95749]/40 bg-[#D95749]/10 text-[#D95749]'
                            : 'border-[#72947B]/40 bg-[#72947B]/10 text-[#72947B]'
                        }`}
                      >
                        {rec.status}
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
