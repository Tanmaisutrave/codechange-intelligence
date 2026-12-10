import { CheckCircle2, Cpu, Search, Sparkles } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { CrossLanguageRobustnessSection } from '../../components/app/CrossLanguageRobustnessSection';
import { CrossRepoGeneralizationSection } from '../../components/app/CrossRepoGeneralizationSection';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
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
  MetricsOverviewResponse,
} from '../../types/api';

function formatNum(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined) return '—';
  return v.toFixed(digits);
}

export function ModelInsightsPage() {
  const { selectedRepo } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const commitParam = searchParams.get('commit');

  const [metrics, setMetrics] = useState<MetricsOverviewResponse | null>(null);
  const [metricsLoading, setMetricsLoading] = useState(true);
  const [metricsError, setMetricsError] = useState<unknown>(null);

  const [crossRepoData, setCrossRepoData] = useState<CrossRepoEvaluationResponse | null>(null);
  const [crossRepoLoading, setCrossRepoLoading] = useState(true);

  const [crossLangData, setCrossLangData] = useState<CrossLanguageEvaluationResponse | null>(null);
  const [crossLangLoading, setCrossLangLoading] = useState(true);

  const [recentCommits, setRecentCommits] = useState<CommitSummaryItem[]>([]);
  const [shaInput, setShaInput] = useState(commitParam ?? '');
  const [explanation, setExplanation] = useState<CommitExplanationResponse | null>(null);
  const [expLoading, setExpLoading] = useState(false);
  const [expError, setExpError] = useState<unknown>(null);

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
    void fetchRepositoryCommits(selectedRepo.id, { limit: 15 })
      .then((res) => {
        if (!active) return;
        setRecentCommits(res.commits);
        const initialTarget = commitParam ?? res.commits[0]?.commit_sha;
        if (initialTarget) {
          setShaInput(initialTarget);
          void loadExplanation(initialTarget);
        }
      })
      .catch(() => {
        if (active && commitParam) {
          void loadExplanation(commitParam);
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

  const selectedEntry = metrics.models.find(
    (m) => m.name === metrics.selected_model_name,
  );
  const maxImp = metrics.global_feature_importance[0]?.mean_abs_shap || 0.05;

  return (
    <div className="space-y-8">
      <PageHeader
        index="05"
        label="SHAP & Model Transparency"
        title="Model Intelligence"
        description="Real evaluation metrics, model comparisons, and live SHAP explanations."
        badge={
          <span className="border border-[#72947B]/45 bg-[#72947B]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#4B6B54] uppercase">
            Live Artifacts Loaded · {metrics.selected_model_name}
          </span>
        }
      />

      <BackendStatusNotice
        connected
        label="Saved Model Artifacts"
        detail={`Selected: ${metrics.selected_model_display_name} v${metrics.model_version} · Frozen threshold ${metrics.selected_threshold} · Trained ${metrics.trained_at_utc.slice(0, 10)}`}
        rightBadge={`${metrics.feature_count} Features`}
      />

      {/* Selected Model Card + Split Summary */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="obsidian-grid-bg flex flex-col justify-between border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8] lg:col-span-6">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-4">
              <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
                <Cpu className="h-3.5 w-3.5" />
                <span>Selected Production Candidate</span>
              </span>
              <span className="border border-[#72947B]/45 bg-[#72947B]/15 px-2.5 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#8BB696] uppercase">
                Selected on Validation
              </span>
            </div>

            <h2 className="mt-4 font-[var(--font-serif)] text-3xl text-[#F3F1E8]">
              {metrics.selected_model_display_name}
            </h2>
            <p className="mt-1 font-[var(--font-mono-label)] text-[12px] text-[#A8A69E]">
              Threshold {metrics.selected_threshold} · Calibration:{' '}
              {metrics.probability_calibrated ? 'Calibrated' : 'Uncalibrated tree-vote probabilities'}
            </p>

            <dl className="mt-6 grid grid-cols-3 gap-3 border-t border-[#31322C] pt-5 font-[var(--font-mono-label)] text-[11px]">
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Val PR-AUC</dt>
                <dd className="mt-1 text-lg text-[#F3F1E8]">
                  {formatNum(selectedEntry?.validation_metrics?.pr_auc)}
                </dd>
              </div>
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Test ROC-AUC</dt>
                <dd className="mt-1 text-lg text-[#F3F1E8]">
                  {formatNum(selectedEntry?.test_metrics?.roc_auc)}
                </dd>
              </div>
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Test PR-AUC</dt>
                <dd className="mt-1 text-lg text-[#F3F1E8]">
                  {formatNum(selectedEntry?.test_metrics?.pr_auc)}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-6 lg:col-span-6">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Chronological Split Integrity
          </span>
          <h3 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Dataset &amp; Known Limitations
          </h3>
          <div className="mt-3 grid grid-cols-3 gap-2 font-[var(--font-mono-label)] text-[11px]">
            {(['train', 'validation', 'test'] as const).map((splitKey) => {
              const s = metrics.splits[splitKey];
              if (!s) return null;
              return (
                <div key={splitKey} className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-3">
                  <span className="text-[9.5px] text-[#77766F] uppercase">{splitKey}</span>
                  <p className="mt-1 font-medium text-[#191A17]">{s.count.toLocaleString()}</p>
                  <p className="text-[10px] text-[#77766F]">
                    {s.positive_count} pos · {s.negative_count} neg
                  </p>
                </div>
              );
            })}
          </div>
          <ul className="mt-4 space-y-2 text-[12.5px] text-[#5C5B55]">
            {metrics.limitations.map((lim) => (
              <li key={lim} className="flex items-start gap-2">
                <span className="mt-2 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>{lim}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Model Comparison Table */}
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
        <div className="border-b border-[#D8D4C8] pb-3.5">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#77766F] uppercase">
            Candidate Comparison
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Validation Selection &amp; Held-Out Test Performance
          </h2>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                <th className="py-2.5 pr-4">Model</th>
                <th className="py-2.5 pr-4">Threshold</th>
                <th className="py-2.5 pr-4">Val PR-AUC</th>
                <th className="py-2.5 pr-4">Val F1</th>
                <th className="py-2.5 pr-4">Test PR-AUC</th>
                <th className="py-2.5 pr-4">Test ROC-AUC</th>
                <th className="py-2.5 pr-4">Test Recall / Prec</th>
                <th className="py-2.5">Test CM (tn/fp/fn/tp)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#D8D4C8]">
              {metrics.models.map((m) => {
                const cm = metrics.confusion_matrices[m.name]?.test;
                const isWinner = m.name === metrics.selected_model_name;
                return (
                  <tr key={m.name} className={isWinner ? 'bg-[#EAE7DC]/55' : ''}>
                    <td className="py-2.5 pr-4 font-medium text-[#191A17]">
                      {m.display_name}{' '}
                      {isWinner && (
                        <span className="ml-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase">
                          [Selected]
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {m.frozen_threshold ?? '—'}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {formatNum(m.validation_metrics?.pr_auc)}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {formatNum(m.validation_metrics?.f1_score)}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {formatNum(m.test_metrics?.pr_auc)}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {formatNum(m.test_metrics?.roc_auc)}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                      {formatNum(m.test_metrics?.recall, 2)} /{' '}
                      {formatNum(m.test_metrics?.precision, 2)}
                    </td>
                    <td className="py-2.5 font-[var(--font-mono-code)] text-[12px] text-[#5C5B55]">
                      {cm ? `${cm.tn} / ${cm.fp} / ${cm.fn} / ${cm.tp}` : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Global Feature Importance */}
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-4">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
              Global SHAP Feature Importance (Top 12)
            </span>
            <h3 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
              Mean |SHAP| Probability Impact — {metrics.selected_model_name}
            </h3>
          </div>
          <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F] uppercase">
            Rolled up across 83 transformed inputs
          </span>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
          {metrics.global_feature_importance.slice(0, 12).map((item) => {
            const widthPct = Math.max(4, Math.round((item.mean_abs_shap / maxImp) * 100));
            return (
              <div
                key={item.feature}
                className="border border-[#D8D4C8] bg-[#EAE7DC]/40 p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
                      #{item.rank}
                    </span>
                    <span className="font-[var(--font-mono-code)] text-[12.5px] text-[#191A17]">
                      {item.feature}
                    </span>
                  </div>
                  <span className="font-[var(--font-mono-label)] text-[11.5px] text-[#191A17]">
                    {item.mean_abs_shap.toFixed(4)}
                  </span>
                </div>
                <div className="mt-2 h-1.5 w-full bg-[#D8D4C8]">
                  <div
                    className="h-full bg-[#C65E3D]"
                    style={{ width: `${widthPct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Live Local SHAP Explanation */}
      <section className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-7">
        <div className="flex flex-col justify-between gap-4 border-b border-[#31322C] pb-5 lg:flex-row lg:items-end">
          <div>
            <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.18em] text-[#C65E3D] uppercase">
              <Sparkles className="h-3.5 w-3.5" />
              Live SHAP Explainability (GET /api/v1/explanations/&#123;sha&#125;)
            </span>
            <h2 className="mt-2 font-[var(--font-serif)] text-3xl text-[#F3F1E8]">
              Local Commit SHAP Attribution
            </h2>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void loadExplanation(shaInput);
            }}
            className="flex flex-wrap items-center gap-2"
          >
            {recentCommits.length > 0 && (
              <select
                value={shaInput}
                onChange={(e) => {
                  setShaInput(e.target.value);
                  void loadExplanation(e.target.value);
                }}
                aria-label="Choose commit for SHAP explanation"
                className="border border-[#31322C] bg-[#232420] px-2.5 py-2 font-[var(--font-mono-code)] text-[11.5px] text-[#F3F1E8]"
              >
                {recentCommits.map((c) => (
                  <option key={c.commit_sha} value={c.commit_sha}>
                    {c.short_sha} · {c.message_headline.slice(0, 40)}
                  </option>
                ))}
              </select>
            )}
            <input
              type="text"
              value={shaInput}
              onChange={(e) => setShaInput(e.target.value)}
              placeholder="40-char commit SHA"
              aria-label="40-character commit SHA for SHAP"
              className="w-64 border border-[#31322C] bg-[#232420] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#F3F1E8]"
            />
            <EditorialButton type="submit" variant="primary" disabled={expLoading}>
              <Search className="h-3.5 w-3.5" />
              <span>{expLoading ? 'Explaining...' : 'Explain SHA'}</span>
            </EditorialButton>
          </form>
        </div>

        <div className="mt-6">
          {expLoading ? (
            <LoadingState label="Computing TreeSHAP local explanation..." />
          ) : expError ? (
            <ErrorState
              title={formatApiError(expError).title}
              description={formatApiError(expError).message}
              onRetry={() => void loadExplanation(shaInput)}
            />
          ) : !explanation ? (
            <EmptyState
              icon={Sparkles}
              eyebrow="No Explanation Loaded"
              title="Enter a 40-character commit SHA above"
              description="Query the live SHAP service to inspect positive and negative risk contributors."
              statusLabel="Idle"
              plannedCapabilities={['Validates SHA additivity before displaying attributions.']}
            />
          ) : (
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-3 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-4">
                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <span className="text-[9.5px] text-[#77766F] uppercase">Risk Probability</span>
                  <p
                    className="mt-1 font-[var(--font-serif)] text-2xl"
                    style={{
                      color:
                        RISK_TIER_COLORS[
                          explanation.predicted_class === 1 ? 'High' : 'Low'
                        ],
                    }}
                  >
                    {(explanation.predicted_risk_probability * 100).toFixed(2)}%
                  </p>
                </div>
                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <span className="text-[9.5px] text-[#77766F] uppercase">Base Value</span>
                  <p className="mt-1 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
                    {(explanation.base_value * 100).toFixed(1)}%
                  </p>
                </div>
                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <span className="text-[9.5px] text-[#77766F] uppercase">Method</span>
                  <p className="mt-1 text-[11px] text-[#F3F1E8]">
                    {explanation.explainer_method}
                  </p>
                </div>
                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <span className="text-[9.5px] text-[#77766F] uppercase">Additivity Check</span>
                  <p className="mt-1 inline-flex items-center gap-1.5 text-[#8BB696]">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {explanation.additivity_check.passed
                      ? `Passed (err=${explanation.additivity_check.additivity_abs_error})`
                      : 'Failed'}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <div className="border border-[#31322C] bg-[#232420] p-4">
                  <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#D95749] uppercase">
                    Top Risk-Increasing Contributors
                  </h3>
                  <ul className="mt-3 space-y-2.5 text-[12.5px]">
                    {explanation.top_positive_contributors.map((c) => (
                      <li key={c.feature} className="border-b border-[#31322C] pb-2">
                        <div className="flex justify-between font-[var(--font-mono-code)] text-[11.5px]">
                          <span className="text-[#F3F1E8]">
                            {c.feature} ={' '}
                            {c.raw_value === null ? 'null' : String(c.raw_value)}
                          </span>
                          <span className="text-[#D95749]">
                            {c.shap_value >= 0 ? '+' : ''}
                            {c.shap_value.toFixed(4)}
                          </span>
                        </div>
                        <p className="mt-1 text-[#A8A69E]">{c.statement}</p>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="border border-[#31322C] bg-[#232420] p-4">
                  <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#8BB696] uppercase">
                    Top Risk-Reducing Contributors
                  </h3>
                  <ul className="mt-3 space-y-2.5 text-[12.5px]">
                    {explanation.top_negative_contributors.map((c) => (
                      <li key={c.feature} className="border-b border-[#31322C] pb-2">
                        <div className="flex justify-between font-[var(--font-mono-code)] text-[11.5px]">
                          <span className="text-[#F3F1E8]">
                            {c.feature} ={' '}
                            {c.raw_value === null ? 'null' : String(c.raw_value)}
                          </span>
                          <span className="text-[#8BB696]">{c.shap_value.toFixed(4)}</span>
                        </div>
                        <p className="mt-1 text-[#A8A69E]">{c.statement}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {explanation.domain_warning && (
                <p
                  role="note"
                  className="border border-[#D99442]/45 bg-[#D99442]/12 px-4 py-3 text-[12px] text-[#F3F1E8]"
                >
                  <strong>Experimental Repository Warning:</strong>{' '}
                  {explanation.domain_warning}
                </p>
              )}

              <p className="border border-[#31322C] bg-[#232420] px-4 py-3 text-[12px] text-[#A8A69E]">
                {explanation.explanation_summary.disclaimer}
              </p>
            </div>
          )}
        </div>
      </section>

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
