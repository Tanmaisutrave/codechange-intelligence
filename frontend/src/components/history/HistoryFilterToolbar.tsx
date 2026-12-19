import { ArrowDownUp, RotateCcw, Search, X } from 'lucide-react';
import type {
  HistoryAnalysisSource,
  HistoryRiskTierFilter,
  HistorySortBy,
  HistorySortOrder,
  RepositorySummaryItem,
} from '../../types/api';

interface HistoryFilterToolbarProps {
  searchInput: string;
  onChangeSearchInput: (value: string) => void;
  onSubmitSearchImmediately: (value: string) => void;
  riskTier: HistoryRiskTierFilter;
  onChangeRiskTier: (value: HistoryRiskTierFilter) => void;
  repositoryId: string;
  onChangeRepositoryId: (value: string) => void;
  modelName: string;
  onChangeModelName: (value: string) => void;
  analysisSource: '' | HistoryAnalysisSource;
  onChangeAnalysisSource: (value: '' | HistoryAnalysisSource) => void;
  dateFrom: string;
  onChangeDateFrom: (value: string) => void;
  dateTo: string;
  onChangeDateTo: (value: string) => void;
  sortBy: HistorySortBy;
  onChangeSortBy: (value: HistorySortBy) => void;
  sortOrder: HistorySortOrder;
  onToggleSortOrder: () => void;
  repositories: RepositorySummaryItem[];
  availableModels: string[];
  hasActiveFilters: boolean;
  onClearFilters: () => void;
  dateRangeError: string | null;
}

export function HistoryFilterToolbar({
  searchInput,
  onChangeSearchInput,
  onSubmitSearchImmediately,
  riskTier,
  onChangeRiskTier,
  repositoryId,
  onChangeRepositoryId,
  modelName,
  onChangeModelName,
  analysisSource,
  onChangeAnalysisSource,
  dateFrom,
  onChangeDateFrom,
  dateTo,
  onChangeDateTo,
  sortBy,
  onChangeSortBy,
  sortOrder,
  onToggleSortOrder,
  repositories,
  availableModels,
  hasActiveFilters,
  onClearFilters,
  dateRangeError,
}: HistoryFilterToolbarProps) {
  const repoIdsInList = new Set(repositories.map((r) => r.repository_id));

  return (
    <section
      aria-label="History search and filters"
      className="space-y-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5"
    >
      <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-12">
        {/* Search across repository, commit SHA, commit message, model */}
        <label className="relative flex items-center lg:col-span-5">
          <span className="sr-only">
            Search repository name, commit SHA, commit message, or model
          </span>
          <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => onChangeSearchInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                onSubmitSearchImmediately(e.currentTarget.value);
              }
            }}
            placeholder="Search repo, commit SHA, message, or model..."
            aria-label="Search history records"
            className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-8 pl-8 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
          />
          {searchInput && (
            <button
              type="button"
              onClick={() => onChangeSearchInput('')}
              aria-label="Clear search query"
              className="absolute right-2 cursor-pointer p-0.5 text-[#77766F] hover:text-[#191A17]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </label>

        {/* Risk tier */}
        <select
          value={riskTier}
          onChange={(e) => onChangeRiskTier(e.target.value as HistoryRiskTierFilter)}
          aria-label="Filter by risk tier"
          className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none lg:col-span-2"
        >
          <option value="ALL">All risk tiers</option>
          <option value="HIGH">High Risk (incl. Critical)</option>
          <option value="CRITICAL">Critical Only</option>
          <option value="MEDIUM">Medium Risk</option>
          <option value="LOW">Low Risk</option>
        </select>

        {/* Repository */}
        <select
          value={repositoryId}
          onChange={(e) => onChangeRepositoryId(e.target.value)}
          aria-label="Filter by repository"
          className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none lg:col-span-3"
        >
          <option value="">All repositories</option>
          {repositories.map((repo) => (
            <option key={repo.repository_id} value={repo.repository_id}>
              {repo.full_name}
              {repo.is_baseline_corpus === false ? ' (External)' : ''}
            </option>
          ))}
          {repositoryId && !repoIdsInList.has(repositoryId) && (
            <option value={repositoryId}>{repositoryId} (Unavailable)</option>
          )}
        </select>

        {/* Model */}
        <select
          value={modelName}
          onChange={(e) => onChangeModelName(e.target.value)}
          aria-label="Filter by model"
          className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none lg:col-span-2"
        >
          <option value="">All models</option>
          {availableModels.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
      </div>

      {/* Second row: source, date range, sorting, clear */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-[#D8D4C8]/80 pt-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={analysisSource}
            onChange={(e) =>
              onChangeAnalysisSource(e.target.value as '' | HistoryAnalysisSource)
            }
            aria-label="Filter by analysis source"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            <option value="">All sources</option>
            <option value="analyze">Analyze (/analyze)</option>
            <option value="predict">Predict (/predict)</option>
            <option value="unknown">Legacy / Unknown</option>
          </select>

          <label className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            <span>From</span>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => onChangeDateFrom(e.target.value)}
              aria-label="Filter from date"
              className="rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
            />
          </label>

          <label className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            <span>To</span>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => onChangeDateTo(e.target.value)}
              aria-label="Filter to date"
              className="rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            <span>Sort</span>
            <select
              value={sortBy}
              onChange={(e) => onChangeSortBy(e.target.value as HistorySortBy)}
              aria-label="Sort history by"
              className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
            >
              <option value="analyzed_at_utc">Analyzed At</option>
              <option value="risk_probability">Predicted Probability</option>
              <option value="risk_tier">Risk Tier</option>
              <option value="repository_name">Repository Name</option>
            </select>
          </label>

          <button
            type="button"
            onClick={onToggleSortOrder}
            aria-label={`Sort direction: ${sortOrder === 'desc' ? 'Descending' : 'Ascending'}`}
            className="inline-flex cursor-pointer items-center gap-1 border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.08em] text-[#191A17] uppercase hover:border-[#C65E3D]"
          >
            <ArrowDownUp className="h-3 w-3 text-[#C65E3D]" />
            <span>{sortOrder === 'desc' ? 'Desc' : 'Asc'}</span>
          </button>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={onClearFilters}
              className="inline-flex cursor-pointer items-center gap-1 border border-[#C65E3D]/60 bg-[#C65E3D]/10 px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.08em] text-[#C65E3D] uppercase hover:bg-[#C65E3D]/20"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Clear Filters</span>
            </button>
          )}
        </div>
      </div>

      {dateRangeError && (
        <p
          role="alert"
          className="font-[var(--font-mono-label)] text-[11px] text-[#B83A2D]"
        >
          {dateRangeError}
        </p>
      )}
    </section>
  );
}
