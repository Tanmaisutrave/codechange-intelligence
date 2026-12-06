import { RotateCcw, Search, ZoomIn, ZoomOut } from 'lucide-react';
import type { DemoRepository } from '../../data/appShellData';
import type { RiskTier } from '../../data/dashboardData';

interface DependencyControlsProps {
  repositories: DemoRepository[];
  selectedRepo: DemoRepository;
  onSelectRepo: (repo: DemoRepository) => void;
  searchQuery: string;
  onChangeSearch: (value: string) => void;
  riskFilter: 'All' | RiskTier;
  onChangeRiskFilter: (value: 'All' | RiskTier) => void;
  depth: 1 | 2;
  onChangeDepth: (depth: 1 | 2) => void;
  zoom: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
}

const RISK_OPTIONS: Array<'All' | RiskTier> = [
  'All',
  'Critical',
  'High',
  'Medium',
  'Low',
];

export function DependencyControls({
  repositories,
  selectedRepo,
  onSelectRepo,
  searchQuery,
  onChangeSearch,
  riskFilter,
  onChangeRiskFilter,
  depth,
  onChangeDepth,
  zoom,
  onZoomIn,
  onZoomOut,
  onReset,
}: DependencyControlsProps) {
  return (
    <section
      aria-label="Dependency graph controls"
      className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:p-5"
    >
      <div className="grid grid-cols-1 gap-3 md:grid-cols-12 md:items-center">
        {/* Repository Selector */}
        <div className="md:col-span-3">
          <label
            htmlFor="dep-repo-select"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Repository
          </label>
          <select
            id="dep-repo-select"
            value={selectedRepo.id}
            onChange={(e) => {
              const found = repositories.find((r) => r.id === e.target.value);
              if (found) onSelectRepo(found);
            }}
            className="mt-1 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-code)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            {repositories.map((repo) => (
              <option key={repo.id} value={repo.id}>
                {repo.name}
              </option>
            ))}
          </select>
        </div>

        {/* Search */}
        <div className="md:col-span-3">
          <label
            htmlFor="dep-search-input"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Search Modules
          </label>
          <div className="relative mt-1 flex items-center">
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#77766F]" />
            <input
              id="dep-search-input"
              type="search"
              value={searchQuery}
              onChange={(e) => onChangeSearch(e.target.value)}
              placeholder="Find file or layer..."
              className="w-full rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] py-1.5 pr-3 pl-8 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
            />
          </div>
        </div>

        {/* Risk Filter */}
        <div className="md:col-span-2">
          <label
            htmlFor="dep-risk-filter"
            className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#77766F] uppercase"
          >
            Risk Tier
          </label>
          <select
            id="dep-risk-filter"
            value={riskFilter}
            onChange={(e) =>
              onChangeRiskFilter(e.target.value as 'All' | RiskTier)
            }
            className="mt-1 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            {RISK_OPTIONS.map((tier) => (
              <option key={tier} value={tier}>
                {tier === 'All' ? 'All tiers' : tier}
              </option>
            ))}
          </select>
        </div>

        {/* Depth Selector */}
        <div className="md:col-span-2">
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

        {/* Zoom & Reset */}
        <div className="flex items-end justify-between gap-2 md:col-span-2 md:justify-end">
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
            onClick={onReset}
            aria-label="Reset dependency graph selection and filters"
            className="inline-flex cursor-pointer items-center gap-1 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <RotateCcw className="h-3 w-3" />
            <span>Reset</span>
          </button>
        </div>
      </div>
    </section>
  );
}
