import { GitBranch, Play, RefreshCw, Sparkles } from 'lucide-react';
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
import { fetchRepositoryCommits } from '../../services/repositoryService';
import type { AnalyzeResponse, CommitSummaryItem } from '../../types/api';

export function RepositoriesPage() {
  const {
    selectedRepo,
    setSelectedRepo,
    backendRepositories,
    reposLoading,
    reposError,
    refreshRepositories,
  } = useWorkspaceContext();

  const [commits, setCommits] = useState<CommitSummaryItem[]>([]);
  const [commitsLoading, setCommitsLoading] = useState(false);
  const [commitsError, setCommitsError] = useState<unknown>(null);

  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<unknown>(null);
  const [analysisResult, setAnalysisResult] = useState<AnalyzeResponse | null>(null);

  const activeRepo =
    backendRepositories.find((r) => r.repository_id === selectedRepo.id) ??
    backendRepositories[0] ??
    null;

  const loadCommits = useCallback(async (repoId: string) => {
    setCommitsLoading(true);
    setCommitsError(null);
    try {
      const res = await fetchRepositoryCommits(repoId, { limit: 15 });
      setCommits(res.commits);
    } catch (err) {
      setCommitsError(err);
    } finally {
      setCommitsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (activeRepo) {
      void loadCommits(activeRepo.repository_id);
    }
  }, [activeRepo, loadCommits]);

  const handleAnalyzeLatest = async () => {
    if (!activeRepo || analyzing) return;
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
          description="Inspect repositories cloned and indexed by the ML backend."
        />
        <LoadingState label="Loading indexed repositories..." />
      </div>
    );
  }

  if (reposError) {
    const formatted = formatApiError(reposError);
    return (
      <div className="space-y-6">
        <PageHeader
          index="01"
          label="Source Management"
          title="Repository Intelligence"
          description="Inspect repositories cloned and indexed by the ML backend."
        />
        <ErrorState
          title={formatted.title}
          description={formatted.message}
          onRetry={refreshRepositories}
        />
      </div>
    );
  }

  if (backendRepositories.length === 0 || !activeRepo) {
    return (
      <div className="space-y-6">
        <PageHeader
          index="01"
          label="Source Management"
          title="Repository Intelligence"
          description="Inspect repositories cloned and indexed by the ML backend."
        />
        <EmptyState
          icon={GitBranch}
          eyebrow="No Indexed Repositories"
          title="No backend-indexed repositories found"
          description="Run backend Git commit extraction first so the prediction engine can inspect real commit history and parent trees."
          statusLabel="Empty Repository Index"
          plannedCapabilities={[
            'Cloned repositories under backend/data/raw/<repo>/ are listed automatically.',
          ]}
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
        description="Real Git repositories indexed on the FastAPI backend."
        badge={
          <EditorialButton
            variant="primary"
            onClick={() => void handleAnalyzeLatest()}
            disabled={analyzing || !activeRepo.model_ready}
          >
            <Play className="h-3.5 w-3.5" />
            <span>{analyzing ? 'Analyzing HEAD...' : 'Analyze Latest Commit'}</span>
          </EditorialButton>
        }
      />

      <BackendStatusNotice
        connected
        label="MVP Indexed Scope"
        detail={activeRepo.mvp_scope_note}
        rightBadge={`${backendRepositories.length} Repo Indexed`}
      />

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
                Live Analysis Complete · {analysisResult.analyzed_commit.short_sha}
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
              Indexed Repositories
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
              return (
                <li key={repo.repository_id}>
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedRepo({
                        ...selectedRepo,
                        id: repo.repository_id,
                        name: repo.full_name,
                      })
                    }
                    className={`w-full cursor-pointer border p-3.5 text-left transition-colors ${
                      isSelected
                        ? 'border-[#C65E3D] bg-[#EAE7DC]/80'
                        : 'border-[#D8D4C8] bg-[#F3F1E8] hover:border-[#C65E3D]/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-[var(--font-mono-code)] text-[13px] font-medium text-[#191A17]">
                        {repo.full_name}
                      </span>
                      <span className="border border-[#72947B]/40 bg-[#72947B]/10 px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#4B6B54] uppercase">
                        {repo.model_ready ? 'Ready' : 'No Model'}
                      </span>
                    </div>
                    <p className="mt-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                      {repo.commits_count.toLocaleString()} commits · {repo.language ?? 'Python'} ·{' '}
                      {repo.default_branch ?? 'master'}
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
                  Repository Telemetry
                </span>
                <h2 className="mt-1 font-[var(--font-serif)] text-3xl text-[#191A17]">
                  {activeRepo.full_name}
                </h2>
              </div>
              <span className="border border-[#D8D4C8] bg-[#EAE7DC] px-2.5 py-1 font-[var(--font-mono-code)] text-[11px] text-[#191A17]">
                HEAD {activeRepo.head_sha ? activeRepo.head_sha.slice(0, 12) : '—'}
              </span>
            </div>

            <dl className="mt-5 grid grid-cols-2 gap-3 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-4">
              <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Commits</dt>
                <dd className="mt-1 text-base text-[#191A17]">
                  {activeRepo.commits_count.toLocaleString()}
                </dd>
              </div>
              <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">GitHub Issues</dt>
                <dd className="mt-1 text-base text-[#191A17]">
                  {activeRepo.issues_count?.toLocaleString() ?? '—'}
                </dd>
              </div>
              <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Pull Requests</dt>
                <dd className="mt-1 text-base text-[#191A17]">
                  {activeRepo.pull_requests_count?.toLocaleString() ?? '—'}
                </dd>
              </div>
              <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">License / Branch</dt>
                <dd className="mt-1 text-base text-[#191A17]">
                  {activeRepo.license_spdx ?? '—'} / {activeRepo.default_branch ?? '—'}
                </dd>
              </div>
            </dl>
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

            {commitsLoading ? (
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
    </div>
  );
}
