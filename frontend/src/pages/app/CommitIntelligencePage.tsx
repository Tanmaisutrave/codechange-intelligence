import { AlertTriangle, Play, Search, Sparkles } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { ExperimentalInferencePanel } from '../../components/app/ExperimentalInferencePanel';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { analyzeCommit } from '../../services/predictionService';
import { fetchRepositoryCommits } from '../../services/repositoryService';
import type { AnalyzeResponse, CommitSummaryItem } from '../../types/api';

export function CommitIntelligencePage() {
  const { selectedRepo, backendRepositories } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialCommitParam = searchParams.get('commit');

  const activeRepoMeta = backendRepositories.find(
    (r) => r.repository_id === selectedRepo.id,
  );
  const activeReady =
    !activeRepoMeta || (activeRepoMeta.indexing_status ?? 'ready') === 'ready';

  const [searchQuery, setSearchQuery] = useState('');
  const [commits, setCommits] = useState<CommitSummaryItem[]>([]);
  const [totalCommits, setTotalCommits] = useState(0);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<unknown>(null);

  const [selectedSha, setSelectedSha] = useState<string>(initialCommitParam ?? '');
  const [customShaInput, setCustomShaInput] = useState<string>(initialCommitParam ?? '');
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<unknown>(null);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);

  // Clears stale prediction when repository switches — intentional reset on dep change.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    setAnalysis(null);
    setAnalyzeError(null);
    if (!initialCommitParam) {
      setSelectedSha('');
      setCustomShaInput('');
    }
  }, [initialCommitParam, selectedRepo.id]);

  const loadCommitList = useCallback(
    async (query: string) => {
      if (!activeReady) {
        setCommits([]);
        setTotalCommits(0);
        setListLoading(false);
        setListError(null);
        return;
      }
      setListLoading(true);
      setListError(null);
      try {
        const res = await fetchRepositoryCommits(selectedRepo.id, {
          search: query.trim() || undefined,
          limit: 40,
        });
        setCommits(res.commits);
        setTotalCommits(res.total_commits);
        if (!initialCommitParam && res.commits.length > 0) {
          setSelectedSha((prev) => prev || res.commits[0].commit_sha);
          setCustomShaInput((prev) => prev || res.commits[0].commit_sha);
        }
      } catch (err) {
        setListError(err);
      } finally {
        setListLoading(false);
      }
    },
    [activeReady, initialCommitParam, selectedRepo.id],
  );

  // Debounced commit list reload when query or repo changes — intentional.
  // eslint-disable-next-line react/set-state-in-effect
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadCommitList(searchQuery);
    }, 180);
    return () => window.clearTimeout(timer);
  }, [loadCommitList, searchQuery]);

  const runAnalysis = useCallback(
    async (shaToAnalyze: string) => {
      const clean = shaToAnalyze.trim();
      if (!clean) return;
      setAnalyzing(true);
      setAnalyzeError(null);
      try {
        const res = await analyzeCommit(selectedRepo.id, clean);
        setAnalysis(res);
        setSelectedSha(res.analyzed_commit.commit_sha);
        setSearchParams({ commit: res.analyzed_commit.commit_sha }, { replace: true });
      } catch (err) {
        setAnalyzeError(err);
      } finally {
        setAnalyzing(false);
      }
    },
    [selectedRepo.id, setSearchParams],
  );

  useEffect(() => {
    if (initialCommitParam) {
      // eslint-disable-next-line react/set-state-in-effect
      void runAnalysis(initialCommitParam);
    }
  }, [initialCommitParam, runAnalysis]);

  return (
    <div className="space-y-8">
      <PageHeader
        index="02"
        label="Change History"
        title="Commit Intelligence"
        description="Run live commit-level ML defect risk inference and inspect diff inputs."
        badge={
          <span className="border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase">
            {selectedRepo.id} · {totalCommits.toLocaleString()} Commits
          </span>
        }
      />

      <BackendStatusNotice
        connected={!listError && activeReady}
        label={
          !activeReady
            ? `Repository Status: ${activeRepoMeta?.indexing_status ?? 'pending'}`
            : listError
              ? 'Backend Error'
              : 'Live Inference Connected'
        }
        detail={
          !activeReady
            ? 'Repository is not ready yet. Check Repositories page for indexing status.'
            : listError
              ? formatApiError(listError).message
              : 'Select an indexed commit or submit any SHA (7–40 hex chars) to run POST /api/v1/analyze.'
        }
      />

      {activeRepoMeta?.domain_warning && (
        <div
          role="note"
          className="flex items-start gap-3 border border-[#D99442]/50 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
          <p>
            <strong>Experimental Model Notice:</strong> {activeRepoMeta.domain_warning}
          </p>
        </div>
      )}

      {/* Search & Custom SHA Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void runAnalysis(customShaInput);
        }}
        className="flex flex-col gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:flex-row sm:items-center"
      >
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#77766F]" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filter commits by SHA, message, or author..."
            aria-label="Filter indexed commits"
            className="w-full border border-[#D8D4C8] bg-[#F3F1E8] py-2 pr-3 pl-9 text-[13px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
          />
        </div>
        <div className="flex flex-1 gap-2">
          <input
            type="text"
            value={customShaInput}
            onChange={(e) => setCustomShaInput(e.target.value)}
            placeholder="Target commit SHA (e.g. 410270fa3b...)"
            aria-label="Target commit SHA for prediction"
            className="w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
          />
          <EditorialButton
            type="submit"
            variant="primary"
            disabled={analyzing || !customShaInput.trim()}
          >
            <Play className="h-3.5 w-3.5" />
            <span>{analyzing ? 'Predicting...' : 'Predict Risk'}</span>
          </EditorialButton>
        </div>
      </form>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Real Indexed Commits List */}
        <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-4 sm:p-5 lg:col-span-5">
          <div className="border-b border-[#D8D4C8] pb-3">
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
              Matching Commits ({commits.length} of {totalCommits.toLocaleString()})
            </span>
          </div>

          {listLoading ? (
            <div className="mt-4">
              <LoadingState label="Fetching commits from backend..." />
            </div>
          ) : listError ? (
            <div className="mt-4">
              <ErrorState
                title={formatApiError(listError).title}
                description={formatApiError(listError).message}
                onRetry={() => void loadCommitList(searchQuery)}
              />
            </div>
          ) : commits.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                icon={Search}
                eyebrow="No Commits Matched"
                title="No commits match your filter"
                description="Try clearing the search query or enter an explicit commit SHA above."
                statusLabel="0 Matches"
                plannedCapabilities={['Supports prefix or full 40-character commit SHAs.']}
              />
            </div>
          ) : (
            <ul className="mt-3 max-h-[620px] divide-y divide-[#D8D4C8] overflow-y-auto">
              {commits.map((c) => {
                const isSelected = c.commit_sha === selectedSha;
                return (
                  <li key={c.commit_sha}>
                    <button
                      type="button"
                      onClick={() => {
                        setCustomShaInput(c.commit_sha);
                        void runAnalysis(c.commit_sha);
                      }}
                      className={`w-full cursor-pointer px-2 py-3 text-left transition-colors ${
                        isSelected ? 'bg-[#EAE7DC]/90' : 'hover:bg-[#EAE7DC]/45'
                      }`}
                    >
                      <div className="flex items-center justify-between font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                        <span className="font-[var(--font-mono-code)] text-[#C65E3D]">
                          {c.short_sha}
                        </span>
                        <span>
                          +{c.additions}/−{c.deletions} · {c.files_changed}f
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[13px] text-[#191A17]">
                        {c.message_headline || '(no commit message)'}
                      </p>
                      <p className="mt-1 font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                        {c.author_name} · {c.timestamp_utc.slice(0, 10)}
                      </p>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* Right: Prediction Result & Diff Context */}
        <section className="lg:col-span-7">
          {analyzing ? (
            <LoadingState label="Computing point-in-time features & ML defect probability..." />
          ) : analyzeError ? (
            <ErrorState
              title={formatApiError(analyzeError).title}
              description={formatApiError(analyzeError).message}
              onRetry={() => void runAnalysis(customShaInput || selectedSha)}
            />
          ) : !analysis ? (
            <EmptyState
              icon={Play}
              eyebrow="Ready for Inference"
              title="Select a commit to run live prediction"
              description="Click any commit on the left or submit a SHA to compute its defect-risk probability with the trained Random Forest model."
              statusLabel="Idle"
              plannedCapabilities={[
                'Outputs risk probability, threshold classification, feature validation, and changed-file context.',
              ]}
            />
          ) : (
            <div className="space-y-6 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
              <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] pb-5 sm:flex-row sm:items-start">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                    <span className="font-[var(--font-mono-code)] text-[#C65E3D]">
                      {analysis.analyzed_commit.commit_sha}
                    </span>
                  </div>
                  <h2 className="mt-2 font-[var(--font-serif)] text-2xl text-[#191A17]">
                    {analysis.analyzed_commit.message_headline || '(no message)'}
                  </h2>
                  <p className="mt-1.5 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                    Author: {analysis.analyzed_commit.author_name} ·{' '}
                    {analysis.analyzed_commit.timestamp_utc} · +{analysis.analyzed_commit.additions}/−
                    {analysis.analyzed_commit.deletions}
                  </p>
                </div>

                <div className="shrink-0 border border-[#31322C] bg-[#1B1C19] px-4 py-3 text-[#F3F1E8]">
                  <span className="block font-[var(--font-mono-label)] text-[9.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
                    ML Risk Probability
                  </span>
                  <div className="mt-1 flex items-baseline gap-2">
                    <span
                      className="font-[var(--font-serif)] text-3xl leading-none"
                      style={{
                        color: RISK_TIER_COLORS[analysis.prediction.risk_category],
                      }}
                    >
                      {(analysis.prediction.risk_probability * 100).toFixed(1)}%
                    </span>
                    <span
                      className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                      style={{
                        color: RISK_TIER_COLORS[analysis.prediction.risk_category],
                        borderColor: `${RISK_TIER_COLORS[analysis.prediction.risk_category]}66`,
                      }}
                    >
                      {analysis.prediction.risk_category}
                    </span>
                  </div>
                </div>
              </div>

              <dl className="grid grid-cols-2 gap-3 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-3">
                <div className="border border-[#D8D4C8] bg-[#EAE7DC]/50 p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Classification</dt>
                  <dd className="mt-1 text-[#191A17]">
                    {analysis.prediction.classification_result} (cls{' '}
                    {analysis.prediction.predicted_class})
                  </dd>
                </div>
                <div className="border border-[#D8D4C8] bg-[#EAE7DC]/50 p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Model &amp; Threshold</dt>
                  <dd className="mt-1 text-[#191A17]">
                    {analysis.prediction.model_name} v{analysis.prediction.model_version} @{' '}
                    {analysis.prediction.threshold_used}
                  </dd>
                </div>
                <div className="border border-[#D8D4C8] bg-[#EAE7DC]/50 p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Feature Check</dt>
                  <dd className="mt-1 text-[#191A17]">
                    {analysis.prediction.feature_count_used} cols (
                    {analysis.prediction.missing_feature_count} null)
                  </dd>
                </div>
              </dl>

              <p className="border border-[#D99442]/45 bg-[#D99442]/10 px-3.5 py-2.5 text-[12px] text-[#191A17]">
                <strong>Probability Note:</strong> {analysis.prediction.calibration_note}{' '}
                Predicted at {analysis.prediction.prediction_timestamp}.
              </p>

              {(analysis.prediction.domain_warning ||
                analysis.prediction.feature_availability_note) && (
                <div
                  role="note"
                  className="space-y-1 border border-[#D99442]/50 bg-[#D99442]/12 px-3.5 py-2.5 text-[12px] text-[#191A17]"
                >
                  {analysis.prediction.domain_warning && (
                    <p>
                      <strong>Domain Validity Warning:</strong>{' '}
                      {analysis.prediction.domain_warning}
                    </p>
                  )}
                  {analysis.prediction.feature_availability_note && (
                    <p>
                      <strong>Feature Availability:</strong>{' '}
                      {analysis.prediction.feature_availability_note}
                    </p>
                  )}
                </div>
              )}

              {/* Changed Files Context */}
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-2.5">
                  <h3 className="font-[var(--font-serif)] text-xl text-[#191A17]">
                    Changed Files ({analysis.changed_files.length})
                  </h3>
                  <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F] uppercase">
                    Commit-Level Scope Only
                  </span>
                </div>
                <p className="mt-2 text-[12px] text-[#77766F]">
                  {analysis.file_risk_limitation}
                </p>

                <ul className="mt-3 max-h-56 divide-y divide-[#D8D4C8] overflow-y-auto border border-[#D8D4C8] bg-[#EAE7DC]/30">
                  {analysis.changed_files.map((cf) => (
                    <li
                      key={`${cf.path}-${cf.status}`}
                      className="flex items-center justify-between gap-2 px-3 py-2 text-[12px]"
                    >
                      <span className="truncate font-[var(--font-mono-code)] text-[#191A17]">
                        {cf.path}
                      </span>
                      <span className="shrink-0 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                        {cf.status} · +{cf.additions}/−{cf.deletions}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {analysis.explanation_available && (
                <div className="flex justify-end">
                  <Link
                    to={`/app/model-insights?commit=${analysis.analyzed_commit.commit_sha}`}
                    className="inline-flex items-center gap-2 border border-[#31322C] bg-[#1B1C19] px-4 py-2 font-[var(--font-mono-label)] text-[11px] text-[#F3F1E8] uppercase hover:border-[#C65E3D]"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[#C65E3D]" />
                    <span>Explain This Prediction with SHAP</span>
                  </Link>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      <ExperimentalInferencePanel
        repositoryId={selectedRepo.id}
        commitSha={selectedSha || customShaInput}
        activeReady={activeReady}
      />
    </div>
  );
}
