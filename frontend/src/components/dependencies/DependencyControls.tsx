import { Maximize2, RefreshCw, RotateCcw, Search, ZoomIn, ZoomOut } from 'lucide-react';
import type { RepositorySummaryItem } from '../../types/api';

interface DependencyControlsProps {
  repositories: RepositorySummaryItem[];
  selectedRepoId: string;
  onSelectRepo: (repoId: string) => void;
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  languageFilter: string;
  availableLanguages: string[];
  onChangeLanguageFilter: (value: string) => void;
  includeExternal: boolean;
  onToggleIncludeExternal: (next: boolean) => void;
  includeUnresolved: boolean;
  onToggleIncludeUnresolved: (next: boolean) => void;
  hubsOnly: boolean;
  onToggleHubsOnly: (next: boolean) => void;
  depth: 1 | 2;
  onChangeDepth: (depth: 1 | 2) => void;
  zoom: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitToScreen: () => void;
  onReset: () => void;
  onRefresh: () => void;
  loading?: boolean;
}

export function DependencyControls({
  repositories,
  selectedRepoId,
  onSelectRepo,
  searchQuery,
  onChangeSearch,
  languageFilter,
  availableLanguages,
  onChangeLanguageFilter,
  includeExternal,
  onToggleIncludeExternal,
  includeUnresolved,
  onToggleIncludeUnresolved,
  hubsOnly,
  onToggleHubsOnly,
  depth,
  onChangeDepth,
  zoom,
  onZoomIn,
  onZoomOut,
  onFitToScreen,
  onReset,
  onRefresh,
  loading = false,
}: DependencyControlsProps) {
  return (
    <section
      aria-label="Dependency graph controls"
      className="space-y-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5"
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-12 lg:items-end">
        {/* Repository Selector */}
        <div className="lg:col-span-3">
          <label
            htmlFor="dep-repo-select"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Repository
          </label>
          <select
            id="dep-repo-select"
            value={selectedRepoId}
            onChange={(e) => onSelectRepo(e.target.value)}
            disabled={repositories.length === 0}
            className="mt-1 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-code)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            {repositories.length === 0 ? (
              <option value={selectedRepoId}>{selectedRepoId}</option>
            ) : (
              repositories.map((repo) => {
                const st = repo.indexing_status ?? 'ready';
                const suffix = st !== 'ready' ? ` (${st})` : '';
                return (
                  <option key={repo.repository_id} value={repo.repository_id}>
                    {repo.full_name}
                    {suffix}
                  </option>
                );
              })
            )}
          </select>
        </div>

        {/* Search */}
        <div className="lg:col-span-3">
          <label
            htmlFor="dep-search-input"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Search Files & Packages
          </label>
          <div className="relative mt-1 flex items-center">
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              id="dep-search-input"
              type="search"
              value={searchQuery}
              onChange={(e) => onChangeSearch(e.target.value)}
              placeholder="Find file, path, or package..."
              className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
            />
          </div>
        </div>

        {/* Language Filter */}
        <div className="lg:col-span-2">
          <label
            htmlFor="dep-language-filter"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Language
          </label>
          <select
            id="dep-language-filter"
            value={languageFilter}
            onChange={(e) => onChangeLanguageFilter(e.target.value)}
            className="mt-1 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            <option value="All">All languages</option>
            {availableLanguages.map((lang) => (
              <option key={lang} value={lang}>
                {lang}
              </option>
            ))}
          </select>
        </div>

        {/* Depth Selector */}
        <div className="lg:col-span-2">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Traversal Depth
          </span>
          <div
            role="group"
            aria-label="Dependency depth"
            className="mt-1 grid grid-cols-2 border border-[#D8D4C8] bg-[#F3F1E8] p-0.5"
          >
            {([1, 2] as const).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => onChangeDepth(d)}
                aria-pressed={depth === d}
                className={`cursor-pointer py-1 font-[var(--font-mono-label)] text-[10.5px] transition-colors ${
                  depth === d
                    ? 'bg-[#1B1C19] text-[#F3F1E8]'
                    : 'text-[#77766F] hover:text-[#191A17]'
                }`}
              >
                {d} Hop{d > 1 ? 's' : ''}
              </button>
            ))}
          </div>
        </div>

        {/* Zoom / Fit / Reset */}
        <div className="flex flex-wrap items-center gap-1.5 sm:col-span-2 lg:col-span-2 lg:justify-end">
          <div className="inline-flex items-center border border-[#D8D4C8] bg-[#F3F1E8]">
            <button
              type="button"
              onClick={onZoomOut}
              aria-label="Zoom out graph"
              className="cursor-pointer p-1.5 text-[#191A17] hover:text-[#C65E3D]"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="border-x border-[#D8D4C8] px-2 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={onZoomIn}
              aria-label="Zoom in graph"
              className="cursor-pointer p-1.5 text-[#191A17] hover:text-[#C65E3D]"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>

          <button
            type="button"
            onClick={onFitToScreen}
            aria-label="Fit graph to screen"
            title="Fit graph to screen"
            className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <Maximize2 className="h-3 w-3" />
            <span>Fit</span>
          </button>

          <button
            type="button"
            onClick={onReset}
            aria-label="Reset dependency graph view and filters"
            title="Reset graph view and filters"
            className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <RotateCcw className="h-3 w-3" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Scope & Refresh Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#D8D4C8] pt-3">
        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex cursor-pointer items-center gap-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
            <input
              type="checkbox"
              checked={includeExternal}
              onChange={(e) => onToggleIncludeExternal(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#C65E3D]"
            />
            <span>External packages</span>
          </label>

          <label className="inline-flex cursor-pointer items-center gap-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
            <input
              type="checkbox"
              checked={includeUnresolved}
              onChange={(e) => onToggleIncludeUnresolved(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#C65E3D]"
            />
            <span>Unresolved imports</span>
          </label>

          <label className="inline-flex cursor-pointer items-center gap-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17]">
            <input
              type="checkbox"
              checked={hubsOnly}
              onChange={(e) => onToggleHubsOnly(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#C65E3D]"
            />
            <span>High-degree hubs only</span>
          </label>
        </div>

        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          aria-label="Refresh dependency graph from backend"
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
          <span>{loading ? 'Refreshing…' : 'Refresh Graph'}</span>
        </button>
      </div>
    </section>
  );
}
