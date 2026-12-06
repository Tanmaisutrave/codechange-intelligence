import { useMemo, useState } from 'react';
import { PageHeader } from '../../components/app/PageHeader';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { AnalysisComparePanel } from '../../components/history/AnalysisComparePanel';
import { HistoryDetailPanel } from '../../components/history/HistoryDetailPanel';
import { HistorySummaryStrip } from '../../components/history/HistorySummaryStrip';
import { HistoryTable } from '../../components/history/HistoryTable';
import { HistoryTimelineChart } from '../../components/history/HistoryTimelineChart';
import {
  DEMO_ANALYSIS_HISTORY,
  type AnalysisHistoryRecord,
} from '../../data/analysisHistoryData';
import { DEMO_REPOSITORIES } from '../../data/appShellData';
import type { RiskTier } from '../../data/dashboardData';

export function AnalysisHistoryPage() {
  const [searchQuery, setSearchQuery] = useState('');
  const [repoFilter, setRepoFilter] = useState('all');
  const [tierFilter, setTierFilter] = useState<'All' | RiskTier>('All');
  const [statusFilter, setStatusFilter] = useState<
    'All' | AnalysisHistoryRecord['status']
  >('All');
  const [sortBy, setSortBy] = useState<'date' | 'risk'>('date');
  const [selectedId, setSelectedId] = useState<string>(
    DEMO_ANALYSIS_HISTORY[0].id,
  );
  const [compareIds, setCompareIds] = useState<string[]>([
    DEMO_ANALYSIS_HISTORY[0].id,
    DEMO_ANALYSIS_HISTORY[1].id,
  ]);

  const filteredRecords = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const list = DEMO_ANALYSIS_HISTORY.filter((rec) => {
      if (repoFilter !== 'all' && rec.repoId !== repoFilter) return false;
      if (tierFilter !== 'All' && rec.riskTier !== tierFilter) return false;
      if (statusFilter !== 'All' && rec.status !== statusFilter) return false;
      if (query) {
        const hit =
          rec.id.toLowerCase().includes(query) ||
          rec.repositoryName.toLowerCase().includes(query) ||
          rec.commitHash.toLowerCase().includes(query);
        if (!hit) return false;
      }
      return true;
    });

    return [...list].sort((a, b) =>
      sortBy === 'risk'
        ? b.riskScore - a.riskScore
        : b.timestampMs - a.timestampMs,
    );
  }, [repoFilter, searchQuery, sortBy, statusFilter, tierFilter]);

  const activeRecord = useMemo(() => {
    return (
      filteredRecords.find((r) => r.id === selectedId) ??
      filteredRecords[0] ??
      null
    );
  }, [filteredRecords, selectedId]);

  const comparedRecords = useMemo(() => {
    return compareIds
      .map((id) => DEMO_ANALYSIS_HISTORY.find((r) => r.id === id))
      .filter((r): r is AnalysisHistoryRecord => Boolean(r));
  }, [compareIds]);

  const handleToggleCompare = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) {
        return prev.filter((item) => item !== id);
      }
      if (prev.length >= 2) {
        return [prev[1], id];
      }
      return [...prev, id];
    });
  };

  return (
    <div className="space-y-8">
      <PageHeader
        index="06"
        label="Historical Audit Log"
        title="Analysis History"
        description="Track repository analyses and understand how code risk evolves over time."
        badge={
          <span className="border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase">
            Simulated Evaluation Log
          </span>
        }
      />

      <DemoDataNotice lastRefreshedLabel="Illustrative historical runs" />

      <HistorySummaryStrip records={filteredRecords} />

      <HistoryTimelineChart
        records={filteredRecords}
        selectedId={activeRecord?.id ?? ''}
        onSelectRecord={setSelectedId}
      />

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <HistoryTable
            records={filteredRecords}
            selectedId={activeRecord?.id ?? ''}
            onSelectRecord={setSelectedId}
            compareIds={compareIds}
            onToggleCompare={handleToggleCompare}
            searchQuery={searchQuery}
            onChangeSearch={setSearchQuery}
            repoFilter={repoFilter}
            onChangeRepoFilter={setRepoFilter}
            tierFilter={tierFilter}
            onChangeTierFilter={setTierFilter}
            statusFilter={statusFilter}
            onChangeStatusFilter={setStatusFilter}
            sortBy={sortBy}
            onChangeSortBy={setSortBy}
            repoOptions={DEMO_REPOSITORIES.map((r) => ({
              id: r.id,
              name: r.name,
            }))}
          />
        </div>

        <div className="xl:col-span-4">
          <HistoryDetailPanel record={activeRecord} />
        </div>
      </div>

      <AnalysisComparePanel
        records={comparedRecords}
        onClearCompare={() => setCompareIds([])}
      />
    </div>
  );
}
