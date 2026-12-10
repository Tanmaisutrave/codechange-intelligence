import {
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { analyzeCommit } from '../../services/predictionService';
import {
  createRepository,
  fetchRepositoryCommits,
  fetchRepositoryStatus,
  reindexRepository,
  validateGitHubHttpsUrl,
} from '../../services/repositoryService';
import type {
  AnalyzeResponse,
  CommitSummaryItem,
  IndexingStatus,
  RepositorySummaryItem,
} from '../../types/api';

const ANALYSIS_STAGES = [
  ['repository_validation', 'Repository validation'],
  ['repository_cloning', 'Repository cloning'],
  ['commit_extraction', 'Commit extraction'],
  ['change_feature_extraction', 'Change and feature extraction'],
  ['ml_inference', 'ML inference'],
  ['shap_explanation_generation', 'SHAP explanation generation'],
  ['results_ready', 'Results ready'],
] as const;

function statusBadgeStyle(st: IndexingStatus | undefined): string {
  if (st === 'ready' || !st) {
    return 'border-[#72947B]/45 bg-[#72947B]/12 text-[#4B6B54]';
  }

  if (st === 'failed') {
    return 'border-[#D95749]/50 bg-[#D95749]/12 text-[#B83B2E]';
  }
  return 'border-[#D99442]/50 bg-[#D99442]/12 text-[#9A631A]';
}

export function RepositoriesPage() {
  const {
    selectedRepo,
    setSelectedRepo,
    backendRepositories,
    reposLoading,
    reposError,
    refreshRepositories,
  } = useWorkspaceContext();

  const [repoUrl, setRepoUrl] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [defaultBranch, setDefaultBranch] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formValidationError, setFormValidationError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<unknown>(null);
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null);

  const [commits, setCommits] = useState<CommitSummaryItem[]>([]);
  const [commitsLoading, setCommitsLoading] = useState(false);
  const [commitsError, setCommitsError] = useState<unknown>(null);

  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<unknown>(null);
  const [analysisResult, setAnalysisResult] = useState<AnalyzeResponse | null>(null);
  const [reindexingId, setReindexingId] = useState<string | null>(null);

  const activeRepo =
    backendRepositories.find((r) => r.repository_id === selectedRepo.id) ??
    backendRepositories[0] ??
    null;

  const activeStatus: IndexingStatus = activeRepo?.indexing_status ?? 'ready';
  const activeReady = activeStatus === 'ready';

  const selectBackendRepo = useCallback(
    (repo: RepositorySummaryItem) => {
      const parts = repo.full_name.split('/');
      const owner = parts.length > 1 ? parts[0] : repo.repository_id;
      const name = parts.length > 1 ? parts[1] : repo.full_name;
      setAnalysisResult(null);
      setAnalyzeError(null);
      setSelectedRepo({
        ...selectedRepo,
        id: repo.repository_id,
        owner,
        name,
        branch: repo.default_branch ?? 'main',
      });
    },
    [selectedRepo, setSelectedRepo],
  );

  const loadCommits = useCallback(async (repoId: string) => {
    setCommitsLoading(true);
    setCommitsError(null);
    try {
      const res = await fetchRepositoryCommits(repoId, { limit: 15 });
      setCommits(res.commits);
    } catch (err) {
      setCommitsError(err);
      setCommits([]);
    } finally {
      setCommitsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (activeRepo && activeReady) {
      // eslint-disable-next-line react/set-state-in-effect
      void loadCommits(activeRepo.repository_id);
    } else {
      setCommits([]);
      setCommitsError(null);
    }
  }, [activeReady, activeRepo, loadCommits]);

  // Poll repositories currently pending, cloning, or indexing until ready/failed.
  const inProgressRepos = backendRepositories.filter(
    (r) =>
      r.indexing_status === 'pending' ||
      r.indexing_status === 'cloning' ||
      r.indexing_status === 'indexing',
  );

  useEffect(() => {
    if (inProgressRepos.length === 0) return;
    const timer = window.setInterval(() => {
      void Promise.all(
        inProgressRepos.map((r) => fetchRepositoryStatus(r.repository_id).catch(() => null)),
      ).then((results) => {
        const settled = results.some(
          (st) => st && (st.indexing_status === 'ready' || st.indexing_status === 'failed'),
        );
        if (settled || results.some(Boolean)) {
          refreshRepositories();
        }
      });
    }, 1500);
    return () => window.clearInterval(timer);
  }, [inProgressRepos, refreshRepositories]);

  const handleAddRepository = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setSubmitSuccess(null);

    const clientErr = validateGitHubHttpsUrl(repoUrl);
    if (clientErr) {
      setFormValidationError(clientErr);
      return;
    }
    setFormValidationError(null);
    setSubmitting(true);

    try {
      const res = await createRepository({
        repository_url: repoUrl.trim(),
        ...(displayName.trim() ? { display_name: displayName.trim() } : {}),
        ...(defaultBranch.trim() ? { default_branch: defaultBranch.trim() } : {}),
      });
      setSubmitSuccess(res.message);
      setRepoUrl('');
      setDisplayName('');
      setDefaultBranch('');
      refreshRepositories();
      selectBackendRepo(res.repository);
    } catch (err) {
      setSubmitError(err);
    } finally {
      setSubmitting(false);
    }
  };

  const handleReindex = async (repoId: string) => {
    setReindexingId(repoId);
    setSubmitError(null);
    try {
      await reindexRepository(repoId);
      refreshRepositories();
    } catch (err) {
      setSubmitError(err);
    } finally {
      setReindexingId(null);
    }
  };

  const handleAnalyzeLatest = async () => {
    if (!activeRepo || analyzing || !activeReady) return;
    setAnalyzing(true);
    setAnalyzeError(null);
    try {
      const res = await analyzeCommit(activeRepo.repository_id);
      setAnalysisResult(res);
    } catch (err) {
      setAnalyzeError(err);
    } finally {
      setAnalyzing(false);
    }
  };

  if (reposLoading && backendRepositories.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          index="01"
          label="Source Management"
          title="Repository Intelligence"
          description="Inspect and onboard Git repositories on the FastAPI ML backend."
        />
        <LoadingState label="Loading indexed repositories..." />
      </div>
    );
  }

  if (reposError && backendRepositories.length === 0) {
    const formatted = formatApiError(reposError);
    return (
      <div className="space-y-6">
        <PageHeader
          index="01"
          label="Source Management"
          title="Repository Intelligence"
          description="Inspect and onboard Git repositories on the FastAPI ML backend."
        />
        <ErrorState
          title={formatted.title}
          description={formatted.message}
          onRetry={refreshRepositories}
        />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <PageHeader
        index="01"
        label="Source Management"
        title="Repository Intelligence"
        description="Onboard public GitHub HTTPS repositories and inspect isolated commit indexes."
        badge={
          <EditorialButton
            variant="primary"
            onClick={() => void handleAnalyzeLatest()}
            disabled={analyzing || !activeRepo || !activeRepo.model_ready || !activeReady}
          >
            <Play className="h-3.5 w-3.5" />
            <span>{analyzing ? 'Analyzing HEAD...' : 'Analyze Latest Commit'}</span>
          </EditorialButton>
        }
      />

      {/* Add External Repository Onboarding Form */}
      <section
        aria-label="Add GitHub repository"
        className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-5 sm:p-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-3.5">
          <div className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-[#C65E3D]" />
            <h2 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
              Add Repository
            </h2>
          </div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            HTTPS GitHub URLs Only · Hook Execution Disabled
          </span>
        </div>

        <form onSubmit={(e) => void handleAddRepository(e)} className="mt-4 space-y-3">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="md:col-span-6">
              <label
                htmlFor="repo-url-input"
                className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#191A17] uppercase"
              >
                GitHub HTTPS URL *
              </label>
              <input
                id="repo-url-input"
                type="url"
                value={repoUrl}
                onChange={(e) => {
                  setRepoUrl(e.target.value);
                  if (formValidationError) setFormValidationError(null);
                }}
                placeholder="https://github.com/pallets/itsdangerous"
                className="mt-1 w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
              />
            </div>

            <div className="md:col-span-3">
              <label
                htmlFor="repo-display-input"
                className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase"
              >
                Display Name (Optional)
              </label>
              <input
                id="repo-display-input"
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="pallets/itsdangerous"
                className="mt-1 w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 text-[13px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
              />
            </div>

            <div className="md:col-span-3">
              <label
                htmlFor="repo-branch-input"
                className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase"
              >
                Default Branch (Optional)
              </label>
              <input
                id="repo-branch-input"
                type="text"
                value={defaultBranch}
                onChange={(e) => setDefaultBranch(e.target.value)}
                placeholder="auto-detect"
                className="mt-1 w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
              />
            </div>
          </div>

          {formValidationError && (
            <p role="alert" className="text-[12.5px] font-medium text-[#B83B2E]">
              {formValidationError}
            </p>
          )}
          {submitError !== null && (
            <div
              role="alert"
              className="border border-[#D95749]/45 bg-[#D95749]/10 px-3.5 py-2.5 text-[12.5px] text-[#B83B2E]"
            >
              <strong>{formatApiError(submitError).title}:</strong>{' '}
              {formatApiError(submitError).message}
            </div>
          )}
          {submitSuccess && (
            <div
              role="status"
              className="border border-[#72947B]/45 bg-[#72947B]/12 px-3.5 py-2.5 text-[12.5px] text-[#35523D]"
            >
              {submitSuccess}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <p className="text-[12px] text-[#77766F]">
              Cloned into isolated storage (original FastAPI corpus remains read-only).
            </p>
            <EditorialButton type="submit" variant="primary" disabled={submitting}>
              <Plus className="h-3.5 w-3.5" />
              <span>{submitting ? 'Submitting...' : 'Onboard & Index'}</span>
            </EditorialButton>
          </div>
        </form>
      </section>

      {backendRepositories.length === 0 || !activeRepo ? (
        <EmptyState
          icon={GitBranch}
          eyebrow="No Indexed Repositories"
          title="No backend-indexed repositories found"
          description="Submit a public GitHub HTTPS URL above or run backend Git extraction."
          statusLabel="Empty Registry"
          plannedCapabilities={[
            'Supports https://github.com/<owner>/<repo> onboarding.',
          ]}
        />
      ) : (
        <>
          <BackendStatusNotice
            connected
            label={
              activeRepo.is_baseline_corpus === false
                ? 'External Onboarded Repository'
                : 'Primary Baseline Corpus'
            }
            detail={activeRepo.mvp_scope_note}
            rightBadge={`${backendRepositories.length} Repo${backendRepositories.length === 1 ? '' : 's'} Registered`}
          />

          {activeRepo.domain_warning && (
            <div
              role="note"
              className="flex items-start gap-3 border border-[#D99442]/50 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
              <p>
                <strong>Experimental Model Notice:</strong> {activeRepo.domain_warning}
              </p>
            </div>
          )}

          {analyzeError !== null && (
            <ErrorState
              title={formatApiError(analyzeError).title}
              description={formatApiError(analyzeError).message}
              onRetry={() => void handleAnalyzeLatest()}
            />
          )}

          {analysisResult && (
            <section
              aria-label="Latest commit analysis output"
              className="border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8]"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] pb-4">
                <div>
                  <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
                    Live Analysis Complete · {analysisResult.repository.full_name} ·{' '}
                    {analysisResult.analyzed_commit.short_sha}
                  </span>
                  <h2 className="mt-1 font-[var(--font-serif)] text-2xl">
                    {analysisResult.analyzed_commit.message_headline || '(no commit message)'}
                  </h2>
                </div>
                <div className="text-right">
                  <span
                    className="font-[var(--font-serif)] text-3xl"
                    style={{
                      color: RISK_TIER_COLORS[analysisResult.prediction.risk_category],
                    }}
                  >
                    {(analysisResult.prediction.risk_probability * 100).toFixed(1)}%
                  </span>
                  <p className="font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E] uppercase">
                    {analysisResult.prediction.risk_category} · Threshold{' '}
                    {analysisResult.prediction.threshold_used}
                  </p>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
                <span>
                  Model: {analysisResult.prediction.model_name} v
                  {analysisResult.prediction.model_version} · Changed files:{' '}
                  {analysisResult.changed_files.length}
                </span>
                {analysisResult.explanation_available && (
                  <Link
                    to={`/app/model-insights?commit=${analysisResult.analyzed_commit.commit_sha}`}
                    className="inline-flex items-center gap-1.5 border border-[#C65E3D] px-3 py-1.5 text-[#F3F1E8] hover:bg-[#C65E3D]/20"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[#C65E3D]" />
                    <span>Inspect SHAP Explanation</span>
                  </Link>
                )}
              </div>
            </section>
          )}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Repository List */}
            <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 lg:col-span-4">
              <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3">
                <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
                  Registered Repositories ({backendRepositories.length})
                </span>
                <button
                  type="button"
                  onClick={refreshRepositories}
                  className="cursor-pointer text-[#77766F] hover:text-[#C65E3D]"
                  aria-label="Refresh repository list"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </button>
              </div>

              <ul className="mt-4 space-y-2.5">
                {backendRepositories.map((repo) => {
                  const isSelected = repo.repository_id === activeRepo.repository_id;
                  const st = repo.indexing_status ?? 'ready';
                  return (
                    <li key={repo.repository_id}>
                      <button
                        type="button"
                        onClick={() => selectBackendRepo(repo)}
                        className={`w-full cursor-pointer border p-3.5 text-left transition-colors ${
                          isSelected
                            ? 'border-[#C65E3D] bg-[#EAE7DC]/80'
                            : 'border-[#D8D4C8] bg-[#F3F1E8] hover:border-[#C65E3D]/60'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-[var(--font-mono-code)] text-[13px] font-medium text-[#191A17]">
                            {repo.full_name}
                          </span>
                          <span
                            className={`inline-flex shrink-0 items-center gap-1 border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase ${statusBadgeStyle(st)}`}
                          >
                            {(st === 'pending' || st === 'cloning' || st === 'indexing') && (
                              <Loader2 className="h-2.5 w-2.5 animate-spin" />
                            )}
                            {st === 'ready' && <CheckCircle2 className="h-2.5 w-2.5" />}
                            {st === 'failed' && <XCircle className="h-2.5 w-2.5" />}
                            <span>{st}</span>
                          </span>
                        </div>
                        <p className="mt-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                          {repo.commits_count.toLocaleString()} commits ·{' '}
                          {repo.language ?? 'Pending'} · {repo.default_branch ?? '—'}
                        </p>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>

            {/* Repository Detail + Commits */}
            <section className="space-y-6 lg:col-span-8">
              <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#D8D4C8] pb-4">
                  <div>
                    <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#77766F] uppercase">
                      {activeRepo.is_baseline_corpus === false
                        ? 'Onboarded External Repository'
                        : 'Baseline Corpus Telemetry'}
                    </span>
                    <h2 className="mt-1 font-[var(--font-serif)] text-3xl text-[#191A17]">
                      {activeRepo.full_name}
                    </h2>
                    {activeRepo.last_indexed_utc && (
                      <p className="mt-1 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                        Last indexed: {activeRepo.last_indexed_utc.slice(0, 19).replace('T', ' ')} UTC
                      </p>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="border border-[#D8D4C8] bg-[#EAE7DC] px-2.5 py-1 font-[var(--font-mono-code)] text-[11px] text-[#191A17]">
                      HEAD {activeRepo.head_sha ? activeRepo.head_sha.slice(0, 12) : '—'}
                    </span>
                    {activeRepo.is_baseline_corpus === false && (
                      <button
                        type="button"
                        onClick={() => void handleReindex(activeRepo.repository_id)}
                        disabled={
                          reindexingId === activeRepo.repository_id ||
                          activeStatus === 'pending' ||
                          activeStatus === 'cloning' ||
                          activeStatus === 'indexing'
                        }
                        className="inline-flex cursor-pointer items-center gap-1.5 border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#191A17] uppercase hover:border-[#C65E3D] disabled:opacity-50"
                      >
                        <RotateCcw className="h-3 w-3 text-[#C65E3D]" />
                        <span>{activeStatus === 'failed' ? 'Retry Index' : 'Re-index'}</span>
                      </button>
                    )}
                  </div>
                </div>

                <dl className="mt-5 grid grid-cols-2 gap-3 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-4">
                  <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                    <dt className="text-[9.5px] text-[#77766F] uppercase">Indexing Status</dt>
                    <dd className="mt-1 text-base text-[#191A17] uppercase">{activeStatus}</dd>
                  </div>
                  <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                    <dt className="text-[9.5px] text-[#77766F] uppercase">Commits</dt>
                    <dd className="mt-1 text-base text-[#191A17]">
                      {activeRepo.commits_count.toLocaleString()}
                    </dd>
                  </div>
                  <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                    <dt className="text-[9.5px] text-[#77766F] uppercase">Default Branch</dt>
                    <dd className="mt-1 text-base text-[#191A17]">
                      {activeRepo.default_branch ?? '—'}
                    </dd>
                  </div>
                  <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                    <dt className="text-[9.5px] text-[#77766F] uppercase">Features / Domain</dt>
                    <dd className="mt-1 text-base text-[#191A17]">
                      {activeRepo.features_indexed ? '68-col Ready' : 'Pending'}
                    </dd>
                  </div>
                </dl>

                {!activeReady && activeStatus !== 'failed' && (
                  <div className="mt-5 border-t border-[#D8D4C8] pt-4">
                    <p className="font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#77766F] uppercase">
                      Analysis progress
                    </p>
                    <ol className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                      {ANALYSIS_STAGES.map(([stage, label], index) => {
                        const currentStage = activeRepo.progress_stage ?? (
                          activeStatus === 'pending'
                            ? 'repository_validation'
                            : activeStatus === 'cloning'
                              ? 'repository_cloning'
                              : 'change_feature_extraction'
                        );
                        const currentIndex = ANALYSIS_STAGES.findIndex(([id]) => id === currentStage);
                        const complete = index < currentIndex;
                        const active = index === currentIndex;
                        return (
                          <li
                            key={stage}
                            className={`border px-3 py-2 text-[11.5px] ${
                              complete
                                ? 'border-[#72947B]/50 bg-[#72947B]/10 text-[#4B6B54]'
                                : active
                                  ? 'border-[#C65E3D] bg-[#C65E3D]/8 text-[#191A17]'
                                  : 'border-[#D8D4C8] bg-[#EAE7DC]/35 text-[#77766F]'
                            }`}
                          >
                            <span className="mr-1.5 font-[var(--font-mono-label)] text-[9.5px]">
                              {String(index + 1).padStart(2, '0')}
                            </span>
                            {label}
                          </li>
                        );
                      })}
                    </ol>
                  </div>
                )}

                {activeStatus === 'failed' && activeRepo.indexing_error && (
                  <div
                    role="alert"
                    className="mt-4 border border-[#D95749]/45 bg-[#D95749]/10 px-4 py-3 text-[13px] text-[#B83B2E]"
                  >
                    <strong>Indexing Failed:</strong> {activeRepo.indexing_error}
                  </div>
                )}
              </div>

              <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
                <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
                  <h3 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
                    Indexed Commits Sample
                  </h3>
                  <Link
                    to="/app/commits"
                    className="font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:underline"
                  >
                    Full Commit Explorer
                  </Link>
                </div>

                {!activeReady ? (
                  <div className="mt-4">
                    <LoadingState
                      label={
                        activeStatus === 'failed'
                          ? 'Indexing failed — retry indexing above to extract commits.'
                          : `Repository is currently ${activeStatus}... polling status automatically.`
                      }
                    />
                  </div>
                ) : commitsLoading ? (
                  <div className="mt-4">
                    <LoadingState label="Loading indexed commits..." />
                  </div>
                ) : commitsError ? (
                  <div className="mt-4">
                    <ErrorState
                      title={formatApiError(commitsError).title}
                      description={formatApiError(commitsError).message}
                      onRetry={() => void loadCommits(activeRepo.repository_id)}
                    />
                  </div>
                ) : (
                  <ul className="mt-3 divide-y divide-[#D8D4C8]">
                    {commits.map((c) => (
                      <li key={c.commit_sha} className="flex items-center justify-between gap-3 py-2.5">
                        <div className="min-w-0">
                          <span className="font-[var(--font-mono-code)] text-[11.5px] text-[#C65E3D]">
                            {c.short_sha}
                          </span>
                          <span className="mx-2 text-[#77766F]">·</span>
                          <span className="truncate text-[13px] text-[#191A17]">
                            {c.message_headline || '(no message)'}
                          </span>
                        </div>
                        <Link
                          to={`/app/commits?commit=${c.commit_sha}`}
                          className="shrink-0 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase hover:text-[#C65E3D]"
                        >
                          Inspect →
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
