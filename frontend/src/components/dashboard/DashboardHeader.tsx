import { ArrowRight, GitBranch, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { DemoRepository } from '../../data/appShellData';
import { DATE_RANGE_OPTIONS, type DateRangeKey } from '../../data/dashboardData';
import { SectionMarker } from '../common/SectionMarker';

interface DashboardHeaderProps {
  selectedRepo: DemoRepository;
  dateRange: DateRangeKey;
  onChangeDateRange: (range: DateRangeKey) => void;
  onRefresh: () => void;
  isRefreshing: boolean;
}

export function DashboardHeader({
  selectedRepo,
  dateRange,
  onChangeDateRange,
  onRefresh,
  isRefreshing,
}: DashboardHeaderProps) {
  return (
    <header className="border-b border-[#D8D4C8] pb-7">
      <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <SectionMarker index="00" label="Analytics Overview" />
            <span className="inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/80 px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
              <span
                className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]"
                aria-hidden="true"
              />
              Demo workspace
            </span>
          </div>

          <h1 className="mt-4 font-[var(--font-serif)] text-[clamp(2.2rem,4vw,3.25rem)] leading-[1.03] tracking-[-0.015em] text-[#191A17]">
            Engineering intelligence, at a glance.
          </h1>

          <p className="mt-3 max-w-2xl text-[15.5px] leading-[1.68] text-[#77766F]">
            Understand code-change risk, identify vulnerable areas and
            prioritize engineering attention.
          </p>

          <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
            <span className="inline-flex items-center gap-1.5 text-[#191A17]">
              <span className="text-[#77766F]">Repository:</span>
              <span className="font-[var(--font-mono-code)] font-medium">
                {selectedRepo.owner}/{selectedRepo.name}
              </span>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <GitBranch className="h-3.5 w-3.5 text-[#C65E3D]" />
              <span>{selectedRepo.branch}</span>
            </span>
            <span>Latest: {selectedRepo.lastCommit}</span>
          </div>
        </div>

        {/* Right Controls: Date Range + Refresh + Analyze Repository CTA */}
        <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:flex-wrap sm:items-center lg:justify-end">
          {/* Date Range Segmented Control */}
          <div
            role="group"
            aria-label="Select analytics date range"
            className="inline-flex border border-[#D8D4C8] bg-[#EAE7DC]/55 p-0.5"
          >
            {DATE_RANGE_OPTIONS.map((option) => {
              const active = option.key === dateRange;
              return (
                <button
                  key={option.key}
                  type="button"
                  onClick={() => onChangeDateRange(option.key)}
                  aria-pressed={active}
                  className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
                    active
                      ? 'bg-[#1B1C19] text-[#F3F1E8]'
                      : 'text-[#77766F] hover:text-[#191A17]'
                  }`}
                >
                  {option.label}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onRefresh}
              disabled={isRefreshing}
              aria-label="Refresh demo analytics"
              className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-3.5 py-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D] disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin text-[#C65E3D]' : ''}`}
              />
              <span>{isRefreshing ? 'Refreshing' : 'Refresh'}</span>
            </button>

            <Link
              to="/app/repositories"
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 text-[13px] font-medium text-[#F3F1E8] transition-colors hover:border-[#A94C31] hover:bg-[#A94C31] sm:flex-initial"
            >
              <span>Analyze Repository</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </header>
  );
}
