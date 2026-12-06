import { GitBranch, GitCommit, Search } from 'lucide-react';
import type { CommitRecord } from '../../data/commitData';
import { RISK_TIER_COLORS, type RiskTier } from '../../data/dashboardData';

interface CommitHistoryListProps {
  commits: CommitRecord[];
  selectedCommitId: string;
  onSelectCommit: (commitId: string) => void;
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  riskFilter: 'All' | RiskTier;
  onChangeRiskFilter: (value: 'All' | RiskTier) => void;
  branchFilter: string;
  onChangeBranchFilter: (value: string) => void;
  branches: string[];
  sortBy: 'date' | 'risk';
  onChangeSortBy: (value: 'date' | 'risk') => void;
  repoFilter: string;
  onChangeRepoFilter: (value: string) => void;
  repoOptions: Array<{ id: string; name: string }>;
}

const RISK_OPTIONS: Array<'All' | RiskTier> = [
  'All',
  'Critical',
  'High',
  'Medium',
  'Low',
];

export function CommitHistoryList({
  commits,
  selectedCommitId,
  onSelectCommit,
  searchQuery,
  onChangeSearch,
  riskFilter,
  onChangeRiskFilter,
  branchFilter,
  onChangeBranchFilter,
  branches,
  sortBy,
  onChangeSortBy,
  repoFilter,
  onChangeRepoFilter,
  repoOptions,
}: CommitHistoryListProps) {
  return (
    <section
      aria-label="Commit history"
      className="flex flex-col border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Filters & Search Bar */}
      <div className="space-y-3 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Commit History ({commits.length})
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

        <label className="relative flex items-center">
          <span className="sr-only">Search commits by message or hash</span>
          <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => onChangeSearch(e.target.value)}
            placeholder="Search commit message or hash..."
            className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
          />
        </label>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          <select
            value={repoFilter}
            onChange={(e) => onChangeRepoFilter(e.target.value)}
            aria-label="Filter by repository"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            <option value="all">All repositories</option>
            {repoOptions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>

          <select
            value={riskFilter}
            onChange={(e) => onChangeRiskFilter(e.target.value as 'All' | RiskTier)}
            aria-label="Filter by risk level"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            {RISK_OPTIONS.map((tier) => (
              <option key={tier} value={tier}>
                {tier === 'All' ? 'All risk tiers' : `${tier} risk`}
              </option>
            ))}
          </select>

          <select
            value={branchFilter}
            onChange={(e) => onChangeBranchFilter(e.target.value)}
            aria-label="Filter by branch"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            <option value="all">All branches</option>
            {branches.map((branch) => (
              <option key={branch} value={branch}>
                {branch}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Commit Rows */}
      <div className="divide-y divide-[#D8D4C8]">
        {commits.length === 0 ? (
          <div className="p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
            No commits match the active filters.
          </div>
        ) : (
          commits.map((commit) => {
            const isSelected = commit.id === selectedCommitId;
            const color = RISK_TIER_COLORS[commit.riskTier];

            return (
              <button
                key={commit.id}
                type="button"
                onClick={() => onSelectCommit(commit.id)}
                aria-pressed={isSelected}
                className={`block w-full cursor-pointer border-l-2 p-4 text-left transition-colors ${
                  isSelected
                    ? 'border-l-[#C65E3D] bg-[#EAE7DC]/75'
                    : 'border-l-transparent bg-[#F3F1E8] hover:bg-[#EAE7DC]/35'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-[var(--font-mono-code)] text-[12px]">
                    <GitCommit className="h-3.5 w-3.5 text-[#C65E3D]" />
                    <span className="font-medium text-[#C65E3D]">
                      {commit.shortHash}
                    </span>
                    <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                      {commit.repoId}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className="font-[var(--font-mono-label)] text-[11.5px] font-medium"
                      style={{ color }}
                    >
                      {commit.riskScore}
                    </span>
                    <span
                      className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                      style={{
                        color,
                        borderColor: `${color}66`,
                        backgroundColor: `${color}14`,
                      }}
                    >
                      {commit.riskTier}
                    </span>
                  </div>
                </div>

                <p className="mt-1.5 text-[14px] font-medium text-[#191A17]">
                  {commit.message}
                </p>

                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                  <span>{commit.author}</span>
                  <span>{commit.dateLabel}</span>
                  <span className="inline-flex items-center gap-1">
                    <GitBranch className="h-3 w-3" />
                    {commit.branch}
                  </span>
                  <span>{commit.filesChanged} files</span>
                  <span>
                    <span className="text-[#72947B]">+{commit.additions}</span> /{' '}
                    <span className="text-[#D95749]">−{commit.deletions}</span>
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
