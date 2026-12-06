import { Search } from 'lucide-react';
import { RISK_TIER_COLORS, type RiskTier } from '../../data/dashboardData';
import type { FileCategory, FileRiskRecord } from '../../data/fileRiskData';

interface FileRiskTableProps {
  files: FileRiskRecord[];
  selectedFileId: string;
  onSelectFile: (fileId: string) => void;
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  tierFilter: 'All' | RiskTier;
  onChangeTierFilter: (value: 'All' | RiskTier) => void;
  typeFilter: 'All' | FileCategory;
  onChangeTypeFilter: (value: 'All' | FileCategory) => void;
  sortBy: 'risk' | 'churn';
  onChangeSortBy: (value: 'risk' | 'churn') => void;
  repoFilter: string;
  onChangeRepoFilter: (value: string) => void;
  repoOptions: Array<{ id: string; name: string }>;
}

const TIERS: Array<'All' | RiskTier> = ['All', 'Critical', 'High', 'Medium', 'Low'];
const FILE_TYPES: Array<'All' | FileCategory> = [
  'All',
  'Service',
  'Auth',
  'Database',
  'Controller',
  'Utility',
  'Test',
];

export function FileRiskTable({
  files,
  selectedFileId,
  onSelectFile,
  searchQuery,
  onChangeSearch,
  tierFilter,
  onChangeTierFilter,
  typeFilter,
  onChangeTypeFilter,
  sortBy,
  onChangeSortBy,
  repoFilter,
  onChangeRepoFilter,
  repoOptions,
}: FileRiskTableProps) {
  return (
    <section
      aria-label="File risk explorer table"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Search & Filter Toolbar */}
      <div className="space-y-3 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Analyzed Modules ({files.length})
          </span>

          <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px]">
            <span className="text-[#77766F]">Sort:</span>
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
            <button
              type="button"
              onClick={() => onChangeSortBy('churn')}
              className={`cursor-pointer border px-2 py-0.5 ${
                sortBy === 'churn'
                  ? 'border-[#191A17] bg-[#1B1C19] text-[#F3F1E8]'
                  : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#77766F] hover:text-[#191A17]'
              }`}
            >
              Change Frequency
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-12">
          <label className="relative flex items-center md:col-span-5">
            <span className="sr-only">Search by file name or path</span>
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onChangeSearch(e.target.value)}
              placeholder="Search file name or path..."
              className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
            />
          </label>

          <select
            value={repoFilter}
            onChange={(e) => onChangeRepoFilter(e.target.value)}
            aria-label="Filter by repository"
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
            aria-label="Filter by risk tier"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-2"
          >
            {TIERS.map((tier) => (
              <option key={tier} value={tier}>
                {tier === 'All' ? 'All tiers' : tier}
              </option>
            ))}
          </select>

          <select
            value={typeFilter}
            onChange={(e) => onChangeTypeFilter(e.target.value as 'All' | FileCategory)}
            aria-label="Filter by file type"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-2"
          >
            {FILE_TYPES.map((t) => (
              <option key={t} value={t}>
                {t === 'All' ? 'All types' : t}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Controlled Horizontal Scroll Table */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[680px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/45 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              <th className="px-4 py-3 font-medium">File</th>
              <th className="px-3 py-3 font-medium">Type</th>
              <th className="px-3 py-3 font-medium">Risk Score</th>
              <th className="px-3 py-3 font-medium">Tier</th>
              <th className="px-3 py-3 font-medium">Churn (30d)</th>
              <th className="px-4 py-3 text-right font-medium">Top Factor</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#D8D4C8] text-[13px]">
            {files.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="px-5 py-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]"
                >
                  No files match the current filter criteria.
                </td>
              </tr>
            ) : (
              files.map((file) => {
                const isSelected = file.id === selectedFileId;
                const color = RISK_TIER_COLORS[file.riskTier];
                const topFactor = file.riskFactors[0]?.label ?? 'Nominal';

                return (
                  <tr
                    key={file.id}
                    onClick={() => onSelectFile(file.id)}
                    tabIndex={0}
                    role="button"
                    aria-pressed={isSelected}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onSelectFile(file.id);
                      }
                    }}
                    className={`cursor-pointer border-l-2 transition-colors focus:outline-none ${
                      isSelected
                        ? 'border-l-[#C65E3D] bg-[#EAE7DC]/80'
                        : 'border-l-transparent hover:bg-[#EAE7DC]/40'
                    }`}
                  >
                    <td className="px-4 py-3">
                      <p className="font-[var(--font-mono-code)] text-[12px] font-medium text-[#191A17]">
                        {file.fileName}
                      </p>
                      <p className="font-[var(--font-mono-code)] text-[10.5px] text-[#77766F]">
                        {file.filePath}
                      </p>
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      {file.fileType}
                    </td>

                    <td className="px-3 py-3">
                      <div className="flex items-center gap-2">
                        <span
                          className="w-6 font-[var(--font-mono-label)] text-[12px] font-medium"
                          style={{ color }}
                        >
                          {file.riskScore}
                        </span>
                        <div className="h-1.5 w-16 bg-[#EAE7DC]">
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

                    <td className="px-3 py-3">
                      <span
                        className="inline-block border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                        style={{
                          color,
                          borderColor: `${color}66`,
                          backgroundColor: `${color}14`,
                        }}
                      >
                        {file.riskTier}
                      </span>
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
                      {file.churn30d} edits · {file.recentCommitCount}c
                    </td>

                    <td className="px-4 py-3 text-right font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      {topFactor}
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
