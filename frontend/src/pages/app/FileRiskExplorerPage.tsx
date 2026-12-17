import {
  AlertTriangle,
  FileCode2,
  GitBranch,
  Info,
  RefreshCw,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { FileDetailPanel } from '../../components/files/FileDetailPanel';
import { FileRiskSummaryStrip } from '../../components/files/FileRiskSummaryStrip';
import {
  FileRiskTable,
  type FileRiskSortOption,
} from '../../components/files/FileRiskTable';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { ApiClientError, formatApiError } from '../../services/apiClient';
import { fetchRepositoryFileRisks } from '../../services/repositoryService';
import type {
  FileRiskCategory,
  FileRiskSortBy,
  FileRiskSortOrder,
  RepositoryFileRiskResponse,
} from '../../types/api';
import { pickDefaultRiskCategory } from '../../utils/fileRiskHelpers';

const PAGE_LIMIT = 100;

function mapSortOption(option: FileRiskSortOption): {
  sortBy: FileRiskSortBy;
  sortOrder: FileRiskSortOrder;
} {
  switch (option) {
    case 'category_asc':
      return { sortBy: 'risk_score', sortOrder: 'asc' };
    case 'filename_asc':
      return { sortBy: 'file_path', sortOrder: 'asc' };
    case 'filename_desc':
      return { sortBy: 'file_path', sortOrder: 'desc' };
    case 'churn_desc':
      return { sortBy: 'churn', sortOrder: 'desc' };
    case 'category_desc':
    case 'risk_desc':
    default:
      return { sortBy: 'risk_score', sortOrder: 'desc' };
  }
}

export function FileRiskExplorerPage() {
  const {
    selectedRepo,
    setSelectedRepo,
    backendRepositories,
    reposLoading,
    reposError,
    refreshRepositories,
  } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialFileParam = searchParams.get('file') ?? '';

  const activeRepo = useMemo(
    () =>
      backendRepositories.find((r) => r.repository_id === selectedRepo.id) ??
      null,
    [backendRepositories, selectedRepo.id],
  );
  const activeRepoName = activeRepo?.full_name ?? selectedRepo.name;
  const activeRepoStatus = activeRepo?.indexing_status ?? 'ready';
  const activeReady = activeRepoStatus === 'ready';

  const [categoryFilter, setCategoryFilter] = useState<'ALL' | FileRiskCategory>(
    initialFileParam ? 'ALL' : 'HIGH',
  );
  const [hasUserPickedCategory, setHasUserPickedCategory] = useState(
    Boolean(initialFileParam),
  );
  const [hasServerQuery, setHasServerQuery] = useState(Boolean(initialFileParam));
  const [searchQuery, setSearchQuery] = useState(initialFileParam);
  const [languageFilter, setLanguageFilter] = useState('All');
  const [sortOption, setSortOption] = useState<FileRiskSortOption>('risk_desc');
  const [offset, setOffset] = useState(0);
  const [selectedFilePath, setSelectedFilePath] = useState(initialFileParam);
  const [reloadNonce, setReloadNonce] = useState(0);

  const [riskData, setRiskData] = useState<RepositoryFileRiskResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const requestIdRef = useRef(0);
  const prevRepoKeyRef = useRef<string>(
    `${selectedRepo.id}|${activeRepo?.head_sha ?? ''}|${activeRepo?.last_indexed_utc ?? ''}`,
  );

  // Reset per-repository filter state cleanly when repository or snapshot changes
  useEffect(() => {
    const repoKey = `${selectedRepo.id}|${activeRepo?.head_sha ?? ''}|${activeRepo?.last_indexed_utc ?? ''}`;
    if (prevRepoKeyRef.current !== repoKey) {
      prevRepoKeyRef.current = repoKey;
      // eslint-disable-next-line react/set-state-in-effect
      setSearchQuery('');
      setLanguageFilter('All');
      setSortOption('risk_desc');
      setOffset(0);
      setSelectedFilePath('');
      setHasUserPickedCategory(false);
      setHasServerQuery(false);
      setCategoryFilter('HIGH');
    }
  }, [activeRepo?.head_sha, activeRepo?.last_indexed_utc, selectedRepo.id]);

  const serverRiskCategory =
    hasServerQuery && categoryFilter !== 'ALL' ? categoryFilter : undefined;

  const loadFileRisks = useCallback(async () => {
    const reqId = ++requestIdRef.current;

    if (!activeReady) {
      setRiskData(null);
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    const { sortBy, sortOrder } = mapSortOption(sortOption);

    try {
      const res = await fetchRepositoryFileRisks(selectedRepo.id, {
        riskCategory: serverRiskCategory,
        search: searchQuery.trim() || undefined,
        language: languageFilter === 'All' ? undefined : languageFilter,
        sortBy,
        sortOrder,
        limit: PAGE_LIMIT,
        offset,
      });
      if (requestIdRef.current !== reqId) return;

      if (!hasUserPickedCategory && !hasServerQuery) {
        const smartDefault = pickDefaultRiskCategory(res);
        setCategoryFilter(smartDefault);
      }
      setRiskData(res);
    } catch (err) {
      if (requestIdRef.current !== reqId) return;
      setError(err);
      setRiskData(null);
    } finally {
      if (requestIdRef.current === reqId) {
        setLoading(false);
      }
    }
  }, [
    activeReady,
    hasServerQuery,
    hasUserPickedCategory,
    languageFilter,
    offset,
    searchQuery,
    selectedRepo.id,
    serverRiskCategory,
    sortOption,
  ]);

  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadFileRisks();
  }, [loadFileRisks, reloadNonce]);

  const handleSelectRepo = (nextRepoId: string) => {
    const found = backendRepositories.find((r) => r.repository_id === nextRepoId);
    if (!found) return;
    if (initialFileParam) {
      setSearchParams({}, { replace: true });
    }
    const parts = found.full_name.split('/');
    setSelectedRepo({
      id: found.repository_id,
      owner: parts.length > 1 ? parts[0] : found.repository_id,
      name: parts.length > 1 ? parts[1] : found.full_name,
      branch: found.default_branch ?? 'main',
      lastCommit: found.head_sha ? found.head_sha.slice(0, 10) : '—',
      lastCommitSummary: found.mvp_scope_note,
      filesTracked: 0,
      commitsIndexed: found.commits_count,
      illustrativeRisk: 'Low',
      illustrativeScore: 0,
      primaryLanguage: found.language ?? 'Unknown',
      recentActivity: [],
    });
  };

  const handleCategoryChange = (next: 'ALL' | FileRiskCategory) => {
    setHasUserPickedCategory(true);
    setHasServerQuery(true);
    setCategoryFilter(next);
    setOffset(0);
  };

  const handleSearchChange = (value: string) => {
    setHasUserPickedCategory(true);
    setHasServerQuery(true);
    setSearchQuery(value);
    setOffset(0);
  };

  const handleLanguageChange = (value: string) => {
    setHasUserPickedCategory(true);
    setHasServerQuery(true);
    setLanguageFilter(value);
    setOffset(0);
  };

  const handleSortChange = (value: FileRiskSortOption) => {
    setHasUserPickedCategory(true);
    setHasServerQuery(true);
    setSortOption(value);
    setOffset(0);
  };

  const handleClearFilters = () => {
    if (initialFileParam) {
      setSearchParams({}, { replace: true });
    }
    setHasUserPickedCategory(true);
    setHasServerQuery(true);
    setCategoryFilter('ALL');
    setSearchQuery('');
    setLanguageFilter('All');
    setSortOption('risk_desc');
    setOffset(0);
  };

  const handleRefresh = () => {
    refreshRepositories();
    setReloadNonce((n) => n + 1);
  };

  const displayedFiles = useMemo(() => {
    const raw = riskData?.files ?? [];
    if (!hasServerQuery && categoryFilter !== 'ALL') {
      return raw.filter((f) => f.risk_category === categoryFilter);
    }
    return raw;
  }, [categoryFilter, hasServerQuery, riskData]);

  const effectiveFilteredCount = useMemo(() => {
    if (!riskData) return 0;
    if (!hasServerQuery && categoryFilter !== 'ALL') {
      if (categoryFilter === 'HIGH') return riskData.high_risk_count;
      if (categoryFilter === 'MEDIUM') return riskData.medium_risk_count;
      if (categoryFilter === 'LOW') return riskData.low_risk_count;
      return riskData.unavailable_count;
    }
    return riskData.filtered_count;
  }, [categoryFilter, hasServerQuery, riskData]);

  const availableLanguages = useMemo(() => {
    const langs = Object.keys(riskData?.language_counts ?? {}).filter(Boolean);
    return langs.sort((a, b) => a.localeCompare(b));
  }, [riskData]);

  const activeSelectedFile = useMemo(() => {
    if (displayedFiles.length === 0) return null;
    const match = displayedFiles.find((f) => f.file_path === selectedFilePath);
    return match ?? displayedFiles[0];
  }, [displayedFiles, selectedFilePath]);

  const hasActiveFilters =
    categoryFilter !== 'ALL' ||
    searchQuery.trim().length > 0 ||
    languageFilter !== 'All' ||
    sortOption !== 'risk_desc';

  const isNotReadyApiError =
    error instanceof ApiClientError && error.status === 409;

  return (
    <div className="space-y-8">
      <PageHeader
        index="03"
        label="File-Level Risk Classification"
        title="File Risk Explorer"
        description="Inspect repository files classified by historical churn, structural code complexity, dependency coupling, and contributor dispersion."
        badge={
          <span className="border border-[#72947B]/50 bg-[#72947B]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#4B6B54] uppercase">
            {riskData?.analysis_status === 'ready'
              ? `LIVE FILE RISK · ${riskData.high_risk_count} High Risk`
              : activeReady
                ? 'HEURISTIC FILE INDICATOR'
                : `INDEXING · ${activeRepoStatus}`}
          </span>
        }
      />

      {/* Repository Bar + Honest Modeling Scope */}
      <div className="space-y-3">
        <div className="flex flex-col gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-1 flex-wrap items-center gap-3">
            <label
              htmlFor="file-risk-repo-select"
              className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase"
            >
              Active Repository
            </label>
            <select
              id="file-risk-repo-select"
              value={selectedRepo.id}
              onChange={(e) => handleSelectRepo(e.target.value)}
              disabled={backendRepositories.length === 0}
              className="min-w-[220px] flex-1 cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-1.5 font-[var(--font-mono-code)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none sm:max-w-sm"
            >
              {backendRepositories.length === 0 ? (
                <option value={selectedRepo.id}>{selectedRepo.id}</option>
              ) : (
                backendRepositories.map((repo) => {
                  const st = repo.indexing_status ?? 'ready';
                  return (
                    <option key={repo.repository_id} value={repo.repository_id}>
                      {repo.full_name}
                      {st !== 'ready' ? ` (${st})` : ''}
                    </option>
                  );
                })
              )}
            </select>
          </div>

          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading || reposLoading}
            aria-label="Refresh file risk analysis"
            className="inline-flex cursor-pointer items-center gap-1.5 self-start rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-60 sm:self-auto"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>{loading ? 'Refreshing…' : 'Refresh Analysis'}</span>
          </button>
        </div>

        <div
          role="note"
          className="flex items-start gap-3 border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
          <p>
            <strong>Honest Indicator Scope:</strong>{' '}
            {riskData?.model_scope_note ??
              'File risk classifications use the deterministic heuristic indicator combining Git churn, structural complexity, and dependency coupling. Production ML model baseline_v1_68 predicts strictly at the commit level.'}
          </p>
        </div>

        <BackendStatusNotice
          connected={!error && !reposError}
          label={error ? 'Backend Error' : 'Connected to File Risk Analyzer'}
          detail={
            error
              ? formatApiError(error).message
              : `Inspecting classified files in ${activeRepoName}`
          }
        />
      </div>

      {/* State 1: Loading */}
      {(reposLoading && backendRepositories.length === 0) ||
      (loading && !riskData) ? (
        <LoadingState
          label={`Loading file risk classifications for ${activeRepoName}...`}
        />
      ) : reposError && backendRepositories.length === 0 ? (
        /* State 2: Repository list error */
        <ErrorState
          title="Unable to load repository registry"
          description={formatApiError(reposError).message}
          onRetry={handleRefresh}
        />
      ) : !activeReady || isNotReadyApiError ? (
        /* State 3: Repository still indexing or failed indexing */
        <section
          role="status"
          className="border border-[#D99442]/50 bg-[#F3F1E8] p-6 sm:p-8"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center border border-[#D99442]/45 bg-[#D99442]/12 text-[#9A631A]">
                <AlertTriangle className="h-5 w-5" />
              </span>
              <div>
                <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#9A631A] uppercase">
                  Repository Not Ready · {activeRepoStatus}
                </span>
                <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                  File risk analysis unavailable until indexing completes
                </h2>
                <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-[#77766F]">
                  {isNotReadyApiError
                    ? formatApiError(error).message
                    : activeRepo?.indexing_error ||
                      `Repository "${activeRepoName}" is currently in "${activeRepoStatus}" state. File risk classification runs automatically once indexing completes.`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/55 px-3.5 py-2 font-[var(--font-mono-label)] text-[11px] text-[#191A17] hover:border-[#C65E3D]"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Refresh Status</span>
              </button>
              <Link
                to="/app/repositories"
                className="inline-flex items-center gap-1.5 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] hover:bg-[#A94C31]"
              >
                <GitBranch className="h-3.5 w-3.5" />
                <span>Open Repositories</span>
              </Link>
            </div>
          </div>
        </section>
      ) : error ? (
        /* State 4: API Failure with Retry */
        <ErrorState
          title="Failed to load file risk classifications"
          description={formatApiError(error).message}
          onRetry={handleRefresh}
        />
      ) : !riskData || riskData.analysis_status === 'failed' ? (
        /* State 5: Backend risk analysis failure */
        <ErrorState
          title="File risk analysis failed"
          description={
            riskData?.message ??
            'File risk scoring could not complete for the current repository snapshot.'
          }
          onRetry={handleRefresh}
        />
      ) : riskData.analysis_status === 'unavailable' ? (
        /* State 6: Unavailable analysis state */
        <EmptyState
          icon={FileCode2}
          eyebrow="Analysis Unavailable"
          repositoryLabel={activeRepoName}
          statusLabel="Unavailable"
          title="File risk analysis is unavailable for this repository"
          description={
            riskData.message ??
            'Neither indexed commit history nor source checkout was found locally.'
          }
          plannedCapabilities={[
            'Re-index this repository from Repositories to extract commits, AST metrics, and file risk classifications',
          ]}
        />
      ) : riskData.analysis_status === 'empty' || riskData.total_files === 0 ? (
        /* State 7: Empty repository state */
        <EmptyState
          icon={FileCode2}
          eyebrow="Empty Repository"
          repositoryLabel={activeRepoName}
          statusLabel="0 Files"
          title="No files indexed for risk classification"
          description={
            riskData.message ??
            'This repository contains zero indexed source or history files.'
          }
          plannedCapabilities={[
            'Select another indexed repository or trigger a re-index after adding source commits',
          ]}
        />
      ) : (
        /* State 8: Live Interactive File Risk Explorer */
        <div className="space-y-6">
          <FileRiskSummaryStrip
            response={riskData}
            activeCategory={categoryFilter}
            onSelectCategory={handleCategoryChange}
          />

          {riskData.high_risk_count === 0 &&
            !hasUserPickedCategory &&
            categoryFilter !== 'HIGH' && (
              <div className="border border-[#72947B]/45 bg-[#72947B]/10 px-4 py-2.5 font-[var(--font-mono-label)] text-[11px] text-[#4B6B54]">
                0 high-risk files detected in {activeRepoName} — showing{' '}
                {categoryFilter === 'ALL' ? 'all available' : categoryFilter.toLowerCase()} risk
                files by default.
              </div>
            )}

          {riskData.message && (
            <div className="border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-2.5 font-[var(--font-mono-label)] text-[11px] text-[#9A631A]">
              {riskData.message}
            </div>
          )}

          <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
            <div className="xl:col-span-7">
              <FileRiskTable
                files={displayedFiles}
                selectedFilePath={activeSelectedFile?.file_path ?? ''}
                onSelectFile={setSelectedFilePath}
                categoryFilter={categoryFilter}
                onChangeCategoryFilter={handleCategoryChange}
                categoryCounts={{
                  all: riskData.total_files,
                  HIGH: riskData.high_risk_count,
                  MEDIUM: riskData.medium_risk_count,
                  LOW: riskData.low_risk_count,
                  UNAVAILABLE: riskData.unavailable_count,
                }}
                searchQuery={searchQuery}
                onChangeSearch={handleSearchChange}
                languageFilter={languageFilter}
                availableLanguages={availableLanguages}
                onChangeLanguageFilter={handleLanguageChange}
                sortOption={sortOption}
                onChangeSortOption={handleSortChange}
                onClearFilters={handleClearFilters}
                hasActiveFilters={hasActiveFilters}
                filteredCount={effectiveFilteredCount}
                offset={offset}
                limit={PAGE_LIMIT}
                hasMore={
                  hasServerQuery
                    ? riskData.has_more
                    : displayedFiles.length < effectiveFilteredCount
                }
                onPageChange={(nextOffset) => {
                  setHasUserPickedCategory(true);
                  setHasServerQuery(true);
                  setOffset(nextOffset);
                }}
                loading={loading}
              />
            </div>

            <div className="xl:col-span-5">
              <FileDetailPanel
                file={activeSelectedFile}
                repositoryId={riskData.repository_id}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
