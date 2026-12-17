import { ChevronLeft, ChevronRight, RotateCcw, Search } from 'lucide-react';
import type { FileRiskCategory, FileRiskItem } from '../../types/api';
import { FILE_RISK_CATEGORY_COLORS } from '../../utils/fileRiskHelpers';

export type FileRiskSortOption =
  | 'risk_desc'
  | 'category_desc'
  | 'category_asc'
  | 'filename_asc'
  | 'filename_desc'
  | 'churn_desc';

interface FileRiskTableProps {
  files: FileRiskItem[];
  selectedFilePath: string;
  onSelectFile: (filePath: string) => void;
  categoryFilter: 'ALL' | FileRiskCategory;
  onChangeCategoryFilter: (next: 'ALL' | FileRiskCategory) => void;
  categoryCounts: {
    all: number;
    HIGH: number;
    MEDIUM: number;
    LOW: number;
    UNAVAILABLE: number;
  };
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  languageFilter: string;
  availableLanguages: string[];
  onChangeLanguageFilter: (value: string) => void;
  sortOption: FileRiskSortOption;
  onChangeSortOption: (value: FileRiskSortOption) => void;
  onClearFilters: () => void;
  hasActiveFilters: boolean;
  filteredCount: number;
  offset: number;
  limit: number;
  hasMore: boolean;
  onPageChange: (nextOffset: number) => void;
  loading?: boolean;
}

export function FileRiskTable({
  files,
  selectedFilePath,
  onSelectFile,
  categoryFilter,
  onChangeCategoryFilter,
  categoryCounts,
  searchQuery,
  onChangeSearch,
  languageFilter,
  availableLanguages,
  onChangeLanguageFilter,
  sortOption,
  onChangeSortOption,
  onClearFilters,
  hasActiveFilters,
  filteredCount,
  offset,
  limit,
  hasMore,
  onPageChange,
  loading = false,
}: FileRiskTableProps) {
  const categoryTabs: Array<{
    key: 'ALL' | FileRiskCategory;
    label: string;
    count: number;
    accent?: string;
  }> = [
    { key: 'ALL', label: 'All Files', count: categoryCounts.all },
    {
      key: 'HIGH',
      label: 'High Risk',
      count: categoryCounts.HIGH,
      accent: FILE_RISK_CATEGORY_COLORS.HIGH.light,
    },
    {
      key: 'MEDIUM',
      label: 'Medium Risk',
      count: categoryCounts.MEDIUM,
      accent: FILE_RISK_CATEGORY_COLORS.MEDIUM.light,
    },
    {
      key: 'LOW',
      label: 'Low Risk',
      count: categoryCounts.LOW,
      accent: FILE_RISK_CATEGORY_COLORS.LOW.light,
    },
  ];

  if (categoryCounts.UNAVAILABLE > 0) {
    categoryTabs.push({
      key: 'UNAVAILABLE',
      label: 'Unavailable',
      count: categoryCounts.UNAVAILABLE,
      accent: FILE_RISK_CATEGORY_COLORS.UNAVAILABLE.light,
    });
  }

  const startIdx = filteredCount === 0 ? 0 : offset + 1;
  const endIdx = Math.min(offset + files.length, filteredCount);

  return (
    <section
      aria-label="File risk explorer table"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Category Tabs + Search / Language / Sort Toolbar */}
      <div className="space-y-4 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5">
        {/* Category Filters */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div
            role="group"
            aria-label="Filter files by risk category"
            className="flex flex-wrap items-center gap-2"
          >
            {categoryTabs.map((tab) => {
              const isActive = categoryFilter === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => onChangeCategoryFilter(tab.key)}
                  aria-pressed={isActive}
                  className={`inline-flex cursor-pointer items-center gap-2 rounded-[2px] border px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
                    isActive
                      ? 'border-[#1B1C19] bg-[#1B1C19] text-[#F3F1E8]'
                      : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17] hover:border-[#C65E3D]'
                  }`}
                >
                  {tab.accent && (
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: tab.accent }}
                      aria-hidden="true"
                    />
                  )}
                  <span>{tab.label}</span>
                  <span
                    className={`rounded-[2px] px-1.5 py-0.5 text-[10px] ${
                      isActive
                        ? 'bg-[#31322C] text-[#F3F1E8]'
                        : 'bg-[#EAE7DC] text-[#77766F]'
                    }`}
                  >
                    {tab.count}
                  </span>
                </button>
              );
            })}
          </div>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={onClearFilters}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Clear Filters</span>
            </button>
          )}
        </div>

        {/* Search, Language & Sort Controls */}
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-12">
          <label className="relative flex items-center md:col-span-5">
            <span className="sr-only">Search by filename or file path</span>
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onChangeSearch(e.target.value)}
              placeholder="Search filename or file path..."
              aria-label="Search filename or file path"
              className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
            />
          </label>

          <select
            value={languageFilter}
            onChange={(e) => onChangeLanguageFilter(e.target.value)}
            aria-label="Filter by programming language"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-3"
          >
            <option value="All">All languages</option>
            {availableLanguages.map((lang) => (
              <option key={lang} value={lang}>
                {lang}
              </option>
            ))}
          </select>

          <select
            value={sortOption}
            onChange={(e) => onChangeSortOption(e.target.value as FileRiskSortOption)}
            aria-label="Sort files"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none md:col-span-4"
          >
            <option value="risk_desc">Sort: Highest Risk Score</option>
            <option value="category_desc">Sort: Risk Category (High → Low)</option>
            <option value="category_asc">Sort: Risk Category (Low → High)</option>
            <option value="filename_asc">Sort: Filename (A → Z)</option>
            <option value="filename_desc">Sort: Filename (Z → A)</option>
            <option value="churn_desc">Sort: Total Line Churn</option>
          </select>
        </div>
      </div>

      {/* Controlled Horizontal Scroll Table */}
      <div className={`overflow-x-auto ${loading ? 'opacity-65 transition-opacity' : ''}`}>
        <table className="w-full min-w-[700px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/45 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              <th className="px-4 py-3 font-medium">File</th>
              <th className="px-3 py-3 font-medium">Language</th>
              <th className="px-3 py-3 font-medium">Risk Indicator</th>
              <th className="px-3 py-3 font-medium">Category</th>
              <th className="px-3 py-3 font-medium">Change Metrics</th>
              <th className="px-4 py-3 text-right font-medium">Risk Factors</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#D8D4C8] text-[13px]">
            {files.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-5 py-10 text-center">
                  <p className="font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
                    {searchQuery.trim()
                      ? `No files match "${searchQuery.trim()}" with the current filters.`
                      : categoryFilter === 'HIGH' && categoryCounts.HIGH === 0
                        ? 'No high-risk files were detected in this repository.'
                        : 'No files match the active filter combination.'}
                  </p>
                  {hasActiveFilters && (
                    <button
                      type="button"
                      onClick={onClearFilters}
                      className="mt-3 cursor-pointer rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-3.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] hover:bg-[#A94C31]"
                    >
                      Clear Filters
                    </button>
                  )}
                </td>
              </tr>
            ) : (
              files.map((file) => {
                const isSelected = file.file_path === selectedFilePath;
                const colorMeta = FILE_RISK_CATEGORY_COLORS[file.risk_category];
                const score = file.risk_score;
                const commits = file.metrics.commit_count;
                const churn = file.metrics.total_churn;
                const cc = file.metrics.cyclomatic_complexity;
                const topFactorSummary =
                  file.supporting_factors.length > 0
                    ? file.supporting_factors
                        .slice(0, 2)
                        .map((f) => f.label)
                        .join(' · ')
                    : file.risk_category === 'UNAVAILABLE'
                      ? 'Insufficient signals'
                      : 'Minimal signals';

                return (
                  <tr
                    key={file.file_path}
                    data-testid={`file-risk-row-${file.file_path}`}
                    onClick={() => onSelectFile(file.file_path)}
                    tabIndex={0}
                    role="button"
                    aria-pressed={isSelected}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onSelectFile(file.file_path);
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
                        {file.file_name}
                      </p>
                      <p className="font-[var(--font-mono-code)] text-[10.5px] text-[#77766F]">
                        {file.file_path}
                      </p>
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      {file.language}
                    </td>

                    <td className="px-3 py-3">
                      {score !== null ? (
                        <div className="flex items-center gap-2">
                          <span
                            className="w-10 font-[var(--font-mono-label)] text-[12px] font-medium"
                            style={{ color: colorMeta.light }}
                          >
                            {score.toFixed(1)}
                          </span>
                          <div className="h-1.5 w-16 bg-[#EAE7DC]">
                            <div
                              className="h-full"
                              style={{
                                width: `${Math.min(100, Math.max(0, score))}%`,
                                backgroundColor: colorMeta.light,
                              }}
                            />
                          </div>
                        </div>
                      ) : (
                        <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                          Unavailable
                        </span>
                      )}
                    </td>

                    <td className="px-3 py-3">
                      <span
                        className="inline-block border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                        style={{
                          color: colorMeta.light,
                          borderColor: `${colorMeta.light}66`,
                          backgroundColor: `${colorMeta.light}14`,
                        }}
                      >
                        {file.risk_category}
                      </span>
                    </td>

                    <td className="px-3 py-3 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
                      <span>
                        {commits !== null ? `${commits}c` : '—'} ·{' '}
                        {churn !== null ? `${churn} churn` : 'no churn'}
                      </span>
                      {cc !== null && (
                        <span className="block text-[10px] text-[#77766F]">
                          CC {cc}
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-3 text-right font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                      {topFactorSummary}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {filteredCount > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#D8D4C8] bg-[#EAE7DC]/35 px-4 py-3 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
          <span>
            Showing {startIdx}–{endIdx} of {filteredCount} matching file
            {filteredCount === 1 ? '' : 's'}
          </span>

          {(offset > 0 || hasMore) && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={offset <= 0 || loading}
                onClick={() => onPageChange(Math.max(0, offset - limit))}
                className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                disabled={!hasMore || loading}
                onClick={() => onPageChange(offset + limit)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
