import {
  Activity,
  ArrowRight,
  Cpu,
  FolderGit2,
  GitCommit,
  History,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { MetricCard } from '../../components/dashboard/MetricCard';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { fetchHealth } from '../../services/healthService';
import { fetchModelMetrics } from '../../services/metricsService';
import { fetchHistory } from '../../services/predictionService';
import { fetchRepositoryCommits } from '../../services/repositoryService';
import type {
  CommitSummaryItem,
  HealthResponse,
  HistoryRecordItem,
  MetricsOverviewResponse,
} from '../../types/api';

export function AppOverviewPage() {
  const { selectedRepo, backendRepositories, reposError, refreshRepositories } =
    useWorkspaceContext();

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [metrics, setMetrics] = useState<MetricsOverviewResponse | null>(null);
  const [history, setHistory] = useState<HistoryRecordItem[]>([]);
  const [recentCommits, setRecentCommits] = useState<CommitSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const activeRepoMeta =
    backendRepositories.find((r) => r.repository_id === selectedRepo.id) ??
    backendRepositories[0];
  const activeReady =
    !activeRepoMeta || (activeRepoMeta.indexing_status ?? 'ready') === 'ready';

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [hRes, mRes, histRes, cRes] = await Promise.all([
        fetchHealth(),
        fetchModelMetrics(),
        fetchHistory(selectedRepo.id, 8),
        activeReady
          ? fetchRepositoryCommits(selectedRepo.id, { limit: 6 })
          : Promise.resolve({
              repository_id: selectedRepo.id,
              total_commits: 0,
              returned_count: 0,
              commits: [],
            }),
      ]);
      setHealth(hRes);
      setMetrics(mRes);
      setHistory(histRes.records);
      setRecentCommits(cRes.commits);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [activeReady, selectedRepo.id]);

  // Intentional async data fetch on mount/selectedRepo change.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadDashboard();
  }, [loadDashboard]);

  if (loading && !health) {
    return (
      <div className="space-y-6">
        <PageHeader
          index="00"
          label="Operational Overview"
          title="Software Risk Analytics"
          description="Real-time ML defect risk intelligence and repository evaluation status."
        />
        <LoadingState label="Connecting to CodeChange Intelligence backend..." />
      </div>
    );
  }

  const effectiveError = error ?? reposError;
  if (effectiveError) {
    const formatted = formatApiError(effectiveError);
    return (
      <div className="space-y-6">
        <PageHeader
          index="00"
          label="Operational Overview"
          title="Software Risk Analytics"
          description="Real-time ML defect risk intelligence and repository evaluation status."
        />
        <BackendStatusNotice
          connected={false}
          label={formatted.title}
          detail={formatted.message}
          rightBadge={formatted.code}
        />
        <ErrorState
          title={formatted.title}
          description={formatted.message}
          onRetry={() => {
            refreshRepositories();
            void loadDashboard();
          }}
        />
      </div>
    );
  }

  const selectedModel = metrics?.models.find(
    (m) => m.name === metrics.selected_model_name,
  );
  const testPrAuc = selectedModel?.test_metrics?.pr_auc;
  const testRocAuc = selectedModel?.test_metrics?.roc_auc;
  const totalTrainedCommits = metrics
    ? (metrics.splits.train?.count ?? 0) +
      (metrics.splits.validation?.count ?? 0) +
      (metrics.splits.test?.count ?? 0)
    : 0;

  return (
    <div className="space-y-8">
      <div className="space-y-4">
        <PageHeader
          index="00"
          label="Operational Overview"
          title="Software Risk Analytics"
          description={`Live ML telemetry for ${activeRepoMeta?.full_name ?? selectedRepo.name}.`}
          badge={
            <button
              type="button"
              onClick={() => void loadDashboard()}
              disabled={loading}
              className="inline-flex cursor-pointer items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase transition-colors hover:border-[#C65E3D] disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 text-[#C65E3D] ${loading ? 'animate-spin' : ''}`}
              />
              <span>{loading ? 'Refreshing...' : 'Refresh Live Data'}</span>
            </button>
          }
        />

        <BackendStatusNotice
          connected={Boolean(health && health.status === 'ok')}
          label="Live Backend Connected"
          detail={`${health?.app_name ?? 'API'} v${health?.version ?? '0.1.0'} · Selected model: ${metrics?.selected_model_display_name ?? 'Unavailable'} (threshold ${metrics?.selected_threshold ?? '—'})`}
          rightBadge={health?.model_loaded ? 'Model Loaded' : 'Model Not Loaded'}
        />

        {activeRepoMeta?.domain_warning && (
          <div
            role="note"
            className="border border-[#D99442]/50 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
          >
            <strong>Experimental Repository Mode ({activeRepoMeta.full_name}):</strong>{' '}
            {activeRepoMeta.domain_warning}
          </div>
        )}
      </div>

      {/* Key Real Metrics */}
      <section aria-label="Live backend metrics">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label="Backend & Repositories"
            value={String(backendRepositories.length)}
            subValue="indexed"
            statusText={health?.model_loaded ? 'Model Ready' : 'Unavailable'}
            statusTone={health?.model_loaded ? 'success' : 'danger'}
            footnote={`${(activeRepoMeta?.commits_count ?? 0).toLocaleString()} commits in ${activeRepoMeta?.full_name ?? selectedRepo.id}`}
            icon={FolderGit2}
            dark
          />
          <MetricCard
            label="Selected ML Model"
            value={
              testRocAuc !== null && testRocAuc !== undefined
                ? testRocAuc.toFixed(3)
                : '—'
            }
            subValue="Test ROC-AUC"
            statusText={metrics?.selected_model_name ?? 'unknown'}
            statusTone="neutral"
            footnote={`Test PR-AUC ${testPrAuc !== null && testPrAuc !== undefined ? testPrAuc.toFixed(3) : '—'} · Threshold ${metrics?.selected_threshold ?? '—'}`}
            icon={Cpu}
          />
          <MetricCard
            label="Supervised Dataset"
            value={totalTrainedCommits.toLocaleString()}
            subValue="commits"
            statusText={`${metrics?.feature_count ?? 0} features`}
            statusTone="success"
            footnote={`${metrics?.unknown_excluded_count ?? 0} right-censored/unknown commits excluded`}
            icon={Activity}
          />
          <MetricCard
            label="Persisted Predictions"
            value={String(history.length)}
            subValue="logged"
            statusText={history.length > 0 ? history[0].risk_category : 'Empty'}
            statusTone={
              history.length > 0 &&
              (history[0].risk_category === 'Critical' ||
                history[0].risk_category === 'High')
                ? 'danger'
                : 'neutral'
            }
            footnote={
              history.length > 0
                ? `Latest: ${history[0].short_sha} (${(history[0].risk_probability * 100).toFixed(1)}%)`
                : 'Analyze a commit to persist predictions'
            }
            icon={History}
          />
        </div>
      </section>

      {/* Quick Actions */}
      <section aria-label="Workspace quick actions">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Link
            to="/app/commits"
            className="group flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 transition-colors hover:border-[#C65E3D]"
          >
            <div>
              <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                <GitCommit className="h-3.5 w-3.5" />
                Live Prediction
              </span>
              <h3 className="mt-2 font-[var(--font-serif)] text-xl text-[#191A17]">
                Analyze a Commit
              </h3>
              <p className="mt-1 text-[13px] text-[#77766F]">
                Score any commit from {activeRepoMeta?.full_name ?? selectedRepo.id} using the fitted pipeline.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] uppercase group-hover:text-[#C65E3D]">
              Open Commit Intelligence <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </Link>

          <Link
            to="/app/model-insights"
            className="group flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 transition-colors hover:border-[#C65E3D]"
          >
            <div>
              <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                <Sparkles className="h-3.5 w-3.5" />
                SHAP Attribution
              </span>
              <h3 className="mt-2 font-[var(--font-serif)] text-xl text-[#191A17]">
                Inspect Model &amp; SHAP
              </h3>
              <p className="mt-1 text-[13px] text-[#77766F]">
                Explore evaluation splits, confusion matrices, global importance, and local SHAP plots.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] uppercase group-hover:text-[#C65E3D]">
              Open Model Insights <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </Link>

          <Link
            to="/app/repositories"
            className="group flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 transition-colors hover:border-[#C65E3D]"
          >
            <div>
              <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                <ShieldAlert className="h-3.5 w-3.5" />
                Indexed Corpus
              </span>
              <h3 className="mt-2 font-[var(--font-serif)] text-xl text-[#191A17]">
                Repository Explorer
              </h3>
              <p className="mt-1 text-[13px] text-[#77766F]">
                Inspect extracted Git history, issue/PR provenance counts, and HEAD scan actions.
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] text-[#191A17] uppercase group-hover:text-[#C65E3D]">
              Open Repositories <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </Link>
        </div>
      </section>

      {/* Recent Persisted Predictions + Indexed Commits */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6 lg:col-span-6">
          <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#77766F] uppercase">
                Persisted Runs
              </span>
              <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                Recent Real Predictions
              </h2>
            </div>
            <Link
              to="/app/history"
              className="font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:underline"
            >
              View All
            </Link>
          </div>

          {history.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                icon={History}
                eyebrow="No Persisted History Yet"
                title="No commit predictions recorded"
                description="Run a live risk prediction from Commit Intelligence or Repositories to store actual model outputs in backend history."
                statusLabel="Empty Ledger"
                plannedCapabilities={[
                  'Persisted predictions display exact SHA, probability, threshold, and risk tier.',
                  'Zero synthetic demo history is invented before real inference runs.',
                ]}
              />
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-[#D8D4C8]">
              {history.map((item) => {
                const color = RISK_TIER_COLORS[item.risk_category];
                return (
                  <li key={item.analysis_id} className="py-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[11px]">
                          <Link
                            to={`/app/commits?commit=${item.commit_sha}`}
                            className="font-[var(--font-mono-code)] text-[#C65E3D] hover:underline"
                          >
                            {item.short_sha}
                          </Link>
                          <span className="text-[#77766F]">·</span>
                          <span className="text-[#77766F]">{item.author_name}</span>
                        </div>
                        <p className="mt-1 truncate text-[13px] text-[#191A17]">
                          {item.message_headline || '(no message)'}
                        </p>
                      </div>
                      <span
                        className="shrink-0 border px-2 py-0.5 font-[var(--font-mono-label)] text-[10.5px] uppercase"
                        style={{ color, borderColor: `${color}66` }}
                      >
                        {(item.risk_probability * 100).toFixed(1)}% · {item.risk_category}
                      </span>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6 lg:col-span-6">
          <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#77766F] uppercase">
                Extracted Git History
              </span>
              <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                Latest Indexed Commits
              </h2>
            </div>
            <Link
              to="/app/commits"
              className="font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D] uppercase hover:underline"
            >
              Explore All
            </Link>
          </div>

          <ul className="mt-4 divide-y divide-[#D8D4C8]">
            {recentCommits.map((c) => (
              <li key={c.commit_sha} className="py-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      <span className="font-[var(--font-mono-code)] text-[#C65E3D]">
                        {c.short_sha}
                      </span>
                      <span>·</span>
                      <span>{c.author_name}</span>
                      <span>·</span>
                      <span>
                        +{c.additions}/−{c.deletions} ({c.files_changed} files)
                      </span>
                    </div>
                    <p className="mt-1 truncate text-[13px] text-[#191A17]">
                      {c.message_headline || '(no message)'}
                    </p>
                  </div>
                  <Link
                    to={`/app/commits?commit=${c.commit_sha}`}
                    className="shrink-0 border border-[#D8D4C8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#191A17] uppercase transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
                  >
                    Predict
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
