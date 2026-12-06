import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '../../components/app/PageHeader';
import { CommitDetailPanel } from '../../components/commits/CommitDetailPanel';
import { CommitHistoryList } from '../../components/commits/CommitHistoryList';
import { CommitSummaryStrip } from '../../components/commits/CommitSummaryStrip';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { DEMO_REPOSITORIES } from '../../data/appShellData';
import { DEMO_COMMITS } from '../../data/commitData';
import type { RiskTier } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function CommitIntelligencePage() {
  const { selectedRepo } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const commitParam = searchParams.get('commit');

  const clearCommitParam = () => {
    if (commitParam) {
      setSearchParams({}, { replace: true });
    }
  };

  const [searchQuery, setSearchQuery] = useState('');
  const [riskFilter, setRiskFilter] = useState<'All' | RiskTier>('All');
  const [branchFilter, setBranchFilter] = useState('all');
  const [repoFilter, setRepoFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<'date' | 'risk'>('date');
  const [manualSelection, setManualSelection] = useState<{
    param: string | null;
    id: string;
  } | null>(null);

  const branches = useMemo(() => {
    return Array.from(new Set(DEMO_COMMITS.map((c) => c.branch)));
  }, []);

  const effectiveRepoFilter = commitParam ? 'all' : repoFilter;

  const filteredCommits = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const list = DEMO_COMMITS.filter((commit) => {
      if (effectiveRepoFilter !== 'all' && commit.repoId !== effectiveRepoFilter) {
        return false;
      }
      if (riskFilter !== 'All' && commit.riskTier !== riskFilter) return false;
      if (branchFilter !== 'all' && commit.branch !== branchFilter) return false;
      if (query) {
        const matchesText =
          commit.message.toLowerCase().includes(query) ||
          commit.shortHash.toLowerCase().includes(query) ||
          commit.author.toLowerCase().includes(query);
        if (!matchesText) return false;
      }
      return true;
    });

    return [...list].sort((a, b) =>
      sortBy === 'risk'
        ? b.riskScore - a.riskScore
        : b.timestampMs - a.timestampMs,
    );
  }, [branchFilter, effectiveRepoFilter, riskFilter, searchQuery, sortBy]);

  const paramMatchedId = useMemo(() => {
    if (!commitParam) return null;
    return (
      DEMO_COMMITS.find(
        (c) => c.shortHash === commitParam || c.id === commitParam,
      )?.id ?? null
    );
  }, [commitParam]);

  const activeCommit = useMemo(() => {
    const preferredId =
      manualSelection && manualSelection.param === commitParam
        ? manualSelection.id
        : paramMatchedId;

    if (preferredId) {
      const found = filteredCommits.find((c) => c.id === preferredId);
      if (found) return found;
    }
    return filteredCommits[0] ?? null;
  }, [commitParam, filteredCommits, manualSelection, paramMatchedId]);

  return (
    <div className="space-y-8">
      <PageHeader
        index="02"
        label="Change History"
        title="Commit Intelligence"
        description="Understand the risk behind every code change."
        badge={
          <button
            type="button"
            onClick={() => {
              clearCommitParam();
              setRepoFilter((prev) =>
                prev === selectedRepo.id ? 'all' : selectedRepo.id,
              );
            }}
            className="cursor-pointer border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase transition-colors hover:border-[#C65E3D]"
          >
            {effectiveRepoFilter === selectedRepo.id
              ? `Scoped: ${selectedRepo.name} (Show all)`
              : `Scope to ${selectedRepo.name}`}
          </button>
        }
      />

      <DemoDataNotice lastRefreshedLabel="Illustrative commits & diffs" />

      <CommitSummaryStrip commits={filteredCommits} />

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <CommitHistoryList
            commits={filteredCommits}
            selectedCommitId={activeCommit?.id ?? ''}
            onSelectCommit={(id) =>
              setManualSelection({ param: commitParam, id })
            }
            searchQuery={searchQuery}
            onChangeSearch={setSearchQuery}
            riskFilter={riskFilter}
            onChangeRiskFilter={setRiskFilter}
            branchFilter={branchFilter}
            onChangeBranchFilter={setBranchFilter}
            branches={branches}
            sortBy={sortBy}
            onChangeSortBy={setSortBy}
            repoFilter={effectiveRepoFilter}
            onChangeRepoFilter={(value) => {
              clearCommitParam();
              setRepoFilter(value);
            }}
            repoOptions={DEMO_REPOSITORIES.map((r) => ({
              id: r.id,
              name: r.name,
            }))}
          />
        </div>

        <div className="xl:col-span-7">
          <CommitDetailPanel commit={activeCommit} />
        </div>
      </div>
    </div>
  );
}
