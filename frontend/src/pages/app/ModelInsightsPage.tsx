import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { CrossLanguageRobustnessSection } from '../../components/app/CrossLanguageRobustnessSection';
import { CrossRepoGeneralizationSection } from '../../components/app/CrossRepoGeneralizationSection';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { DatasetTransparencySection } from '../../components/model-insights/DatasetTransparencySection';
import { EvaluationMetricsGrid } from '../../components/model-insights/EvaluationMetricsGrid';
import { GlobalFeatureImportance } from '../../components/model-insights/GlobalFeatureImportance';
import { KnownLimitationsSection } from '../../components/model-insights/KnownLimitationsSection';
import { ModelComparisonSection } from '../../components/model-insights/ModelComparisonSection';
import { ModelOverviewCard } from '../../components/model-insights/ModelOverviewCard';
import { ShapExplanation } from '../../components/model-insights/ShapExplanation';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { fetchHealth } from '../../services/healthService';
import {
  fetchCommitExplanation,
  fetchCrossLanguageEvaluation,
  fetchCrossRepoEvaluation,
  fetchModelMetrics,
} from '../../services/metricsService';
import { fetchRepositoryCommits } from '../../services/repositoryService';
import type {
  CommitExplanationResponse,
  CommitSummaryItem,
  CrossLanguageEvaluationResponse,
  CrossRepoEvaluationResponse,
  HealthResponse,
  MetricsOverviewResponse,
} from '../../types/api';

export function ModelInsightsPage() {
  const { selectedRepo } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const commitParam = searchParams.get('commit');

  const [metrics, setMetrics] = useState<MetricsOverviewResponse | null>(null);
  const [healthData, setHealthData] = useState<HealthResponse | null>(null);
  const [metricsLoading, setMetricsLoading] = useState(true);
  const [metricsError, setMetricsError] = useState<unknown>(null);
  const [shapView, setShapView] = useState<'all' | 'global' | 'individual'>('all');

  const [crossRepoData, setCrossRepoData] = useState<CrossRepoEvaluationResponse | null>(null);
  const [crossRepoLoading, setCrossRepoLoading] = useState(true);

  const [crossLangData, setCrossLangData] = useState<CrossLanguageEvaluationResponse | null>(null);
  const [crossLangLoading, setCrossLangLoading] = useState(true);

  const [recentCommits, setRecentCommits] = useState<CommitSummaryItem[]>([]);
  const [shaInput, setShaInput] = useState(commitParam ?? '');
  const [explanation, setExplanation] = useState<CommitExplanationResponse | null>(null);
  const [expLoading, setExpLoading] = useState(false);
  const [expError, setExpError] = useState<unknown>(null);
  const prevRepoIdRef = useRef<string>(selectedRepo.id);

  const loadMetrics = useCallback(async () => {
    setMetricsLoading(true);
    setMetricsError(null);
    try {
      const m = await fetchModelMetrics();
      setMetrics(m);
    } catch (err) {
      setMetricsError(err);
    } finally {
      setMetricsLoading(false);
    }
  }, []);

  const loadExplanation = useCallback(
    async (sha: string) => {
      const clean = sha.trim();
      if (!clean) return;
      setExpLoading(true);
      setExpError(null);
      try {
        const res = await fetchCommitExplanation(clean, selectedRepo.id);
        setExplanation(res);
        setShaInput(res.commit_sha);
        setSearchParams({ commit: res.commit_sha }, { replace: true });
      } catch (err) {
        setExplanation(null);
        setExpError(err);
      } finally {
        setExpLoading(false);
      }
    },
    [selectedRepo.id, setSearchParams],
  );

  // Intentional parallel async fetches for cross-repo and cross-language metrics on mount.
  // setCrossRepoLoading(true) and setCrossLangLoading(true) are synchronous resets
  // needed before the async calls; suppressed as a known intentional pattern.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadMetrics();
    let active = true;
    void fetchHealth()
      .then((res) => {
        if (active) setHealthData(res);
      })
      .catch(() => {
        if (active) setHealthData(null);
      });
    setCrossRepoLoading(true);
    void fetchCrossRepoEvaluation()
      .then((res) => {
        if (active) setCrossRepoData(res);
      })
      .catch(() => {
        if (active) setCrossRepoData(null);
      })
      .finally(() => {
        if (active) setCrossRepoLoading(false);
      });
    setCrossLangLoading(true);
    void fetchCrossLanguageEvaluation()
      .then((res) => {
        if (active) setCrossLangData(res);
      })
      .catch(() => {
        if (active) setCrossLangData(null);
      })
      .finally(() => {
        if (active) setCrossLangLoading(false);
      });
    return () => {
      active = false;
    };
  }, [loadMetrics]);

  useEffect(() => {
    let active = true;
    const switchedRepo = prevRepoIdRef.current !== selectedRepo.id;
    prevRepoIdRef.current = selectedRepo.id;
    const effectiveCommitParam = switchedRepo ? null : commitParam;
    if (switchedRepo && commitParam) {
      setSearchParams({}, { replace: true });
    }

    void fetchRepositoryCommits(selectedRepo.id, { limit: 15 })
      .then((res) => {
        if (!active) return;
        setRecentCommits(res.commits);
        const initialTarget = effectiveCommitParam ?? res.commits[0]?.commit_sha;
        if (initialTarget) {
          setShaInput(initialTarget);
          void loadExplanation(initialTarget);
        } else {
          setShaInput('');
          setExplanation(null);
          setExpError(null);
        }
      })
      .catch(() => {
        if (active && effectiveCommitParam) {
          void loadExplanation(effectiveCommitParam);
        }
      });
    return () => {
      active = false;
    };
  }, [selectedRepo.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (metricsLoading && !metrics) {
    return (
      <div className="space-y-6">
        <PageHeader
          index="05"
          label="SHAP & Model Transparency"
          title="Model Intelligence"
          description="Real evaluation metrics, frozen thresholds, and live TreeSHAP attributions."
        />
        <LoadingState label="Loading saved ML model evaluation metrics & SHAP rankings..." />
      </div>
    );
  }

  if (metricsError || !metrics) {
    const formatted = formatApiError(metricsError);
    return (
      <div className="space-y-6">
        <PageHeader
          index="05"
          label="SHAP & Model Transparency"
          title="Model Intelligence"
          description="Real evaluation metrics, frozen thresholds, and live TreeSHAP attributions."
        />
        <ErrorState
          title={formatted.title}
          description={formatted.message}
          onRetry={() => void loadMetrics()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <PageHeader
        index="05"
        label="Model Transparency Center"
        title="Model Intelligence"
        description="Understand how the active commit-risk model works, how well it performs, what historical data trained it, which features drive predictions, and where its limits lie."
        badge={
          <span className="border border-[#72947B]/45 bg-[#72947B]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#4B6B54] uppercase">
            Live Artifacts Loaded · {metrics.selected_model_name || 'unavailable'}
          </span>
        }
      />

      <BackendStatusNotice
        connected
        label="Saved Model Artifacts"
        detail={`Selected: ${metrics.selected_model_display_name || 'Unavailable'} v${metrics.model_version || '—'} · Frozen threshold ${metrics.selected_threshold ?? '—'} · Trained ${metrics.trained_at_utc ? metrics.trained_at_utc.slice(0, 10) : '—'}`}
        rightBadge={`${metrics.feature_count ?? '—'} Features`}
      />

      <nav
        aria-label="Model Intelligence sections"
        className="flex flex-wrap items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/55 px-4 py-3 font-[var(--font-mono-label)] text-[10.5px] uppercase"
      >
        <span className="mr-1 text-[#77766F]">Jump to:</span>
        <a
          href="#active-model-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          01 Active Model
        </a>
        <a
          href="#model-performance-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          02 Performance
        </a>
        <a
          href="#dataset-transparency-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          03 Dataset
        </a>
        <a
          href="#shap-overview-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          04 SHAP
        </a>
        <a
          href="#compare-models-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          05 Model Comparison
        </a>
        <a
          href="#known-limitations-heading"
          className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
        >
          06 Limitations
        </a>
      </nav>

      {/* 1. Active Model Overview */}
      <ModelOverviewCard metrics={metrics} health={healthData} />

      {/* 2. Model Performance */}
      <EvaluationMetricsGrid metrics={metrics} />

      {/* 3. Training Data and Dataset Transparency */}
      <DatasetTransparencySection metrics={metrics} />

      {/* 4. SHAP Explainability (Overall + Individual Commit Views) */}
      <section aria-labelledby="shap-overview-heading" className="space-y-5">
        <div className="flex flex-col justify-between gap-4 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:flex-row sm:items-end sm:p-6">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
              Explainability &amp; Feature Attributions
            </span>
            <h2
              id="shap-overview-heading"
              className="mt-1.5 font-[var(--font-serif)] text-3xl text-[#191A17]"
            >
              Why Did the Model Make This Prediction?
            </h2>
            <p className="mt-2 max-w-2xl text-[14.5px] leading-relaxed text-[#5C5B55]">
              SHAP helps explain how different input features influence a machine learning
              prediction.
            </p>
          </div>

          <div
            role="group"
            aria-label="Select SHAP explanation view"
            className="inline-flex shrink-0 border border-[#D8D4C8] bg-[#EAE7DC]/60 p-1"
          >
            <button
              type="button"
              onClick={() => setShapView('all')}
              aria-pressed={shapView === 'all'}
              className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
                shapView === 'all'
                  ? 'bg-[#1B1C19] text-[#F3F1E8]'
                  : 'text-[#5C5B55] hover:text-[#191A17]'
              }`}
            >
              Both Views
            </button>
            <button
              type="button"
              onClick={() => setShapView('global')}
              aria-pressed={shapView === 'global'}
              className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
                shapView === 'global'
                  ? 'bg-[#1B1C19] text-[#F3F1E8]'
                  : 'text-[#5C5B55] hover:text-[#191A17]'
              }`}
            >
              Overall Model
            </button>
            <button
              type="button"
              onClick={() => setShapView('individual')}
              aria-pressed={shapView === 'individual'}
              className={`cursor-pointer px-3 py-1.5 font-[var(--font-mono-label)] text-[11px] transition-colors ${
                shapView === 'individual'
                  ? 'bg-[#1B1C19] text-[#F3F1E8]'
                  : 'text-[#5C5B55] hover:text-[#191A17]'
              }`}
            >
              Individual Commit
            </button>
          </div>
        </div>

        {(shapView === 'all' || shapView === 'global') && (
          <GlobalFeatureImportance
            items={metrics.global_feature_importance}
            selectedModelName={metrics.selected_model_name}
          />
        )}

        {(shapView === 'all' || shapView === 'individual') && (
          <ShapExplanation
            repositoryId={selectedRepo.id}
            recentCommits={recentCommits}
            shaInput={shaInput}
            onChangeShaInput={setShaInput}
            onSubmitSha={(sha) => void loadExplanation(sha)}
            explanation={explanation}
            loading={expLoading}
            error={expError}
            onRetry={() => void loadExplanation(shaInput)}
          />
        )}
      </section>

      {/* 5. Model Comparison */}
      <ModelComparisonSection metrics={metrics} crossRepoData={crossRepoData} />

      {/* 6. Known Limitations */}
      <KnownLimitationsSection metrics={metrics} />

      <CrossRepoGeneralizationSection
        data={crossRepoData}
        loading={crossRepoLoading}
      />

      <CrossLanguageRobustnessSection
        data={crossLangData}
        loading={crossLangLoading}
      />
    </div>
  );
}
