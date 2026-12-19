import { History, RefreshCw, SearchX } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { FeedbackBanner } from '../../components/app/FeedbackBanner';
import { PageHeader } from '../../components/app/PageHeader';
import { HistoryDetailPanel } from '../../components/history/HistoryDetailPanel';
import { HistoryFilterToolbar } from '../../components/history/HistoryFilterToolbar';
import { HistoryPagination } from '../../components/history/HistoryPagination';
import { HistorySummaryStrip } from '../../components/history/HistorySummaryStrip';
import { HistoryTable } from '../../components/history/HistoryTable';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { fetchHistory } from '../../services/predictionService';
import type {
  HistoryAnalysisSource,
  HistoryListResponse,
  HistoryRecordItem,
  HistoryRiskTierFilter,
  HistorySortBy,
  HistorySortOrder,
  HistorySummaryStats,
} from '../../types/api';

function buildFallbackSummary(data: HistoryListResponse, isFiltered: boolean): HistorySummaryStats {
  const high = data.records.filter(
    (r) => r.risk_category === 'High' || r.risk_category === 'Critical',
  ).length;
  const critical = data.records.filter((r) => r.risk_category === 'Critical').length;
  const medium = data.records.filter((r) => r.risk_category === 'Medium').length;
  const low = data.records.filter((r) => r.risk_category === 'Low').length;
  return {
    total_records: data.total_count,
    high_risk_count: high,
    critical_risk_count: critical,
    medium_risk_count: medium,
    low_risk_count: low,
    distinct_repositories: new Set(data.records.map((r) => r.repository_id)).size,
    distinct_commits: new Set(data.records.map((r) => r.commit_sha.toLowerCase())).size,
    scope: isFiltered ? 'filtered' : 'all',
  };
}

function HistoryLoadingSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading persisted analysis history">
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, idx) => (
          <div
            key={idx}
            className="h-24 animate-pulse border border-[#D8D4C8] bg-[#EAE7DC]/60 p-4"
          />
        ))}
      </div>
      <div className="h-24 animate-pulse border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4" />
      <div className="space-y-2 border border-[#D8D4C8] bg-[#F3F1E8] p-5">
        {Array.from({ length: 5 }).map((_, idx) => (
          <div key={idx} className="h-10 animate-pulse bg-[#EAE7DC]/70" />
        ))}
      </div>
      <p className="sr-only">Loading persisted analysis history...</p>
    </div>
  );
}

export function AnalysisHistoryPage() {
  const { selectedRepo, setSelectedRepo, backendRepositories } = useWorkspaceContext();

  const [data, setData] = useState<HistoryListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  // Filter, search, sort & pagination state
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [riskTier, setRiskTier] = useState<HistoryRiskTierFilter>('ALL');
  const [repositoryId, setRepositoryId] = useState('');
  const [modelName, setModelName] = useState('');
  const [analysisSource, setAnalysisSource] = useState<'' | HistoryAnalysisSource>('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sortBy, setSortBy] = useState<HistorySortBy>('analyzed_at_utc');
  const [sortOrder, setSortOrder] = useState<HistorySortOrder>('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [knownModels, setKnownModels] = useState<string[]>([]);

  const [selectedRecord, setSelectedRecord] = useState<HistoryRecordItem | null>(null);
  const requestSeqRef = useRef(0);
  const hasLoadedOnceRef = useRef(false);

  const dateRangeError =
    dateFrom && dateTo && dateFrom > dateTo
      ? "'From' date must not be later than 'To' date."
      : null;

  const hasActiveFilters = Boolean(
    debouncedSearch.trim() ||
      riskTier !== 'ALL' ||
      repositoryId ||
      modelName ||
      analysisSource ||
      dateFrom ||
      dateTo,
  );

  // Debounce search input before hitting backend API.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (debouncedSearch !== searchInput) {
        setDebouncedSearch(searchInput);
        setPage(1);
      }
    }, 250);
    return () => window.clearTimeout(timer);
  }, [debouncedSearch, searchInput]);

  // Close detail drawer on Escape.
  useEffect(() => {
    if (!selectedRecord) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedRecord(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [selectedRecord]);

  const loadHistory = useCallback(
    async (options?: { manualRefresh?: boolean }) => {
      if (dateRangeError) return;
      const reqId = ++requestSeqRef.current;

      if (!hasLoadedOnceRef.current) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }
      setError(null);

      try {
        const res = await fetchHistory({
          repositoryId: repositoryId || undefined,
          search: debouncedSearch.trim() || undefined,
          riskTier: riskTier === 'ALL' ? undefined : riskTier,
          modelName: modelName || undefined,
          analysisSource: analysisSource || undefined,
          dateFrom: dateFrom || undefined,
          dateTo: dateTo || undefined,
          sortBy,
          sortOrder,
          page,
          pageSize,
        });
        if (reqId !== requestSeqRef.current) return;

        hasLoadedOnceRef.current = true;
        setData(res);
        setKnownModels((prev) => {
          const next = new Set(prev);
          for (const rec of res.records) {
            if (rec.model_name) next.add(rec.model_name);
          }
          return Array.from(next).sort();
        });
        if (options?.manualRefresh) {
          setFeedbackMessage(
            `Ledger refreshed — ${res.total_count} matching analysis record(s).`,
          );
        }
      } catch (err) {
        if (reqId !== requestSeqRef.current) return;
        setError(err);
        if (options?.manualRefresh) {
          setFeedbackMessage(null);
        }
      } finally {
        if (reqId === requestSeqRef.current) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [
      analysisSource,
      dateFrom,
      dateRangeError,
      dateTo,
      debouncedSearch,
      modelName,
      page,
      pageSize,
      repositoryId,
      riskTier,
      sortBy,
      sortOrder,
    ],
  );

  // Trigger initial & query-synchronized fetch cleanly.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadHistory();
  }, [loadHistory]);

  const handleActivateRepository = useCallback(
    (targetRepoId: string) => {
      const target = backendRepositories.find((r) => r.repository_id === targetRepoId);
      if (target && selectedRepo.id !== target.repository_id) {
        const parts = target.full_name.split('/');
        setSelectedRepo({
          ...selectedRepo,
          id: target.repository_id,
          owner: parts.length > 1 ? parts[0] : target.repository_id,
          name: parts.length > 1 ? parts[1] : target.full_name,
          branch: target.default_branch ?? 'main',
        });
      }
    },
    [backendRepositories, selectedRepo, setSelectedRepo],
  );

  const handleClearFilters = useCallback(() => {
    setSearchInput('');
    setDebouncedSearch('');
    setRiskTier('ALL');
    setRepositoryId('');
    setModelName('');
    setAnalysisSource('');
    setDateFrom('');
    setDateTo('');
    setSortBy('analyzed_at_utc');
    setSortOrder('desc');
    setPage(1);
    setFeedbackMessage(null);
  }, []);

  const summary = useMemo<HistorySummaryStats>(() => {
    if (!data) {
      return {
        total_records: 0,
        high_risk_count: 0,
        critical_risk_count: 0,
        medium_risk_count: 0,
        low_risk_count: 0,
        distinct_repositories: 0,
        distinct_commits: 0,
        scope: hasActiveFilters ? 'filtered' : 'all',
      };
    }
    return data.summary ?? buildFallbackSummary(data, hasActiveFilters);
  }, [data, hasActiveFilters]);

  const availableModels = useMemo(() => {
    const merged = new Set(knownModels);
    if (modelName) merged.add(modelName);
    return Array.from(merged).sort();
  }, [knownModels, modelName]);

  const records = data?.records ?? [];
  const totalCount = data?.total_count ?? 0;
  const totalPages = data?.total_pages ?? (totalCount > 0 ? Math.ceil(totalCount / pageSize) : 0);
  const hasPreviousPage = data?.has_previous_page ?? (page > 1 && totalPages > 0);
  const hasNextPage = data?.has_next_page ?? (data?.has_more ?? page < totalPages);

  const selectedSameCommitCount = selectedRecord
    ? records.filter(
        (r) => r.commit_sha.toLowerCase() === selectedRecord.commit_sha.toLowerCase(),
      ).length
    : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        index="06"
        label="Historical Audit Center"
        title="Analysis History"
        description="Track, search, and review historical commit-risk predictions across your repositories."
        badge={
          <button
            type="button"
            onClick={() => void loadHistory({ manualRefresh: true })}
            disabled={loading || refreshing}
            className="inline-flex cursor-pointer items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase hover:border-[#C65E3D] disabled:cursor-wait disabled:opacity-65"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-[#C65E3D] ${loading || refreshing ? 'animate-spin' : ''}`}
            />
            <span>{refreshing ? 'Refreshing...' : 'Refresh Ledger'}</span>
          </button>
        }
      />

      <BackendStatusNotice
        connected={!error}
        label={error ? 'Backend Unavailable' : 'Audit Ledger Policy'}
        detail={
          error
            ? formatApiError(error).message
            : 'Every entry represents an analysis event recorded by CodeChange Intelligence.'
        }
        rightBadge={
          refreshing
            ? 'Refreshing...'
            : `${totalCount} ${hasActiveFilters ? 'Matching' : 'Total'} Record(s)`
        }
      />

      <FeedbackBanner
        message={feedbackMessage}
        tone="success"
        onDismiss={() => setFeedbackMessage(null)}
      />

      {loading && !data ? (
        <HistoryLoadingSkeleton />
      ) : error && !data ? (
        <ErrorState
          title={formatApiError(error).title}
          description={formatApiError(error).message}
          onRetry={() => void loadHistory()}
        />
      ) : (
        <>
          <HistorySummaryStrip
            summary={summary}
            activeRiskTier={riskTier}
            activeRepoFilter={repositoryId}
            onSelectRiskTier={(tier) => {
              setRiskTier(tier);
              setPage(1);
            }}
            onClearRepoFilter={() => {
              setRepositoryId('');
              setPage(1);
            }}
          />

          <HistoryFilterToolbar
            searchInput={searchInput}
            onChangeSearchInput={(val) => setSearchInput(val)}
            onSubmitSearchImmediately={(val) => {
              setSearchInput(val);
              setDebouncedSearch(val);
              setPage(1);
            }}
            riskTier={riskTier}
            onChangeRiskTier={(val) => {
              setRiskTier(val);
              setPage(1);
            }}
            repositoryId={repositoryId}
            onChangeRepositoryId={(val) => {
              setRepositoryId(val);
              setPage(1);
            }}
            modelName={modelName}
            onChangeModelName={(val) => {
              setModelName(val);
              setPage(1);
            }}
            analysisSource={analysisSource}
            onChangeAnalysisSource={(val) => {
              setAnalysisSource(val);
              setPage(1);
            }}
            dateFrom={dateFrom}
            onChangeDateFrom={(val) => {
              setDateFrom(val);
              setPage(1);
            }}
            dateTo={dateTo}
            onChangeDateTo={(val) => {
              setDateTo(val);
              setPage(1);
            }}
            sortBy={sortBy}
            onChangeSortBy={(val) => {
              setSortBy(val);
              setPage(1);
            }}
            sortOrder={sortOrder}
            onToggleSortOrder={() => {
              setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'));
              setPage(1);
            }}
            repositories={backendRepositories}
            availableModels={availableModels}
            hasActiveFilters={hasActiveFilters}
            onClearFilters={handleClearFilters}
            dateRangeError={dateRangeError}
          />

          {error && (
            <ErrorState
              title="Refresh Failed"
              description={formatApiError(error).message}
              onRetry={() => void loadHistory({ manualRefresh: true })}
            />
          )}

          {records.length === 0 ? (
            hasActiveFilters ? (
              <section
                aria-label="No matching history results"
                className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center"
              >
                <SearchX className="mx-auto h-7 w-7 text-[#C65E3D]" />
                <h3 className="mt-3 font-[var(--font-serif)] text-xl text-[#191A17]">
                  {debouncedSearch.trim()
                    ? `No analysis records match "${debouncedSearch.trim()}"`
                    : riskTier !== 'ALL'
                      ? `No ${riskTier.toLowerCase()} risk analyses match the active filters`
                      : 'No analysis records match the selected filters'}
                </h3>
                <p className="mx-auto mt-2 max-w-lg text-[13px] text-[#56554E]">
                  Try broadening your search term, clearing the date range, or resetting active filters.
                </p>
                <button
                  type="button"
                  onClick={handleClearFilters}
                  className="mt-4 inline-flex cursor-pointer items-center border border-[#C65E3D] bg-[#C65E3D] px-4 py-1.5 font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] text-[#F3F1E8] uppercase hover:opacity-90"
                >
                  Clear All Filters
                </button>
              </section>
            ) : (
              <EmptyState
                icon={History}
                eyebrow="Empty Analysis Ledger"
                title="No persisted analyses recorded yet"
                description="Run a live commit risk prediction in Commit Intelligence or Repositories to persist real evaluations here."
                statusLabel="0 Stored Records"
                plannedCapabilities={[
                  'Persists commit SHA, predicted probability, threshold tier, model version, and timestamp.',
                  'Supports searching, multi-filtering, sorting, and event-level inspection without deleting repeated commit analyses.',
                ]}
              />
            )
          ) : (
            <div className="space-y-4">
              {selectedRecord && (
                <HistoryDetailPanel
                  record={selectedRecord}
                  repositories={backendRepositories}
                  sameCommitCount={selectedSameCommitCount}
                  onFilterByCommit={(sha) => {
                    setSearchInput(sha);
                    setDebouncedSearch(sha);
                    setPage(1);
                  }}
                  onActivateRepository={handleActivateRepository}
                  onClose={() => setSelectedRecord(null)}
                />
              )}

              <HistoryTable
                records={records}
                selectedAnalysisId={selectedRecord?.analysis_id ?? null}
                onSelectRecord={(rec) =>
                  setSelectedRecord((prev) =>
                    prev?.analysis_id === rec.analysis_id ? null : rec,
                  )
                }
                repositories={backendRepositories}
                onActivateRepository={handleActivateRepository}
                refreshing={refreshing}
              />

              <HistoryPagination
                page={page}
                pageSize={pageSize}
                totalPages={totalPages}
                totalCount={totalCount}
                hasPreviousPage={hasPreviousPage}
                hasNextPage={hasNextPage}
                onChangePage={(nextPage) => setPage(nextPage)}
                onChangePageSize={(nextSize) => {
                  setPageSize(nextSize);
                  setPage(1);
                }}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
