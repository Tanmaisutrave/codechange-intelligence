import { CheckCircle2, ChevronDown, GitCommit, Search, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import type { CommitExplanationResponse, CommitSummaryItem } from '../../types/api';
import { formatApiError } from '../../services/apiClient';
import { getFeatureDescription } from '../../utils/featureDescriptions';
import { EmptyState } from '../app/EmptyState';
import { ErrorState } from '../app/ErrorState';
import { LoadingState } from '../app/LoadingState';
import { EditorialButton } from '../common/EditorialButton';

export interface ShapExplanationProps {
  repositoryId: string;
  recentCommits: CommitSummaryItem[];
  shaInput: string;
  onChangeShaInput: (value: string) => void;
  onSubmitSha: (sha: string) => void;
  explanation: CommitExplanationResponse | null;
  loading: boolean;
  error: unknown;
  onRetry: () => void;
}

export function ShapExplanation({
  repositoryId,
  recentCommits,
  shaInput,
  onChangeShaInput,
  onSubmitSha,
  explanation,
  loading,
  error,
  onRetry,
}: ShapExplanationProps) {
  const [expandedDetailFeature, setExpandedDetailFeature] = useState<string | null>(null);

  const combinedContributors = explanation
    ? [
        ...explanation.top_positive_contributors,
        ...explanation.top_negative_contributors,
      ]
        .slice(0, 10)
        .sort((a, b) => Math.abs(b.shap_value) - Math.abs(a.shap_value))
    : [];

  const maxAbsContribution = combinedContributors.reduce(
    (max, item) => Math.max(max, Math.abs(item.shap_value)),
    0.001,
  );

  const isElevated = explanation?.predicted_class === 1;
  const predictionResultLabel = explanation
    ? isElevated
      ? 'Elevated Risk (Class 1)'
      : 'Below Threshold (Class 0)'
    : 'Unavailable';

  return (
    <section
      aria-labelledby="individual-shap-heading"
      className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-7"
    >
      {/* Header + Commit Selection Form */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#31322C] pb-5 lg:flex-row lg:items-end">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.18em] text-[#C65E3D] uppercase">
            <Sparkles className="h-3.5 w-3.5" />
            <span>
              Individual Commit Explanation ·{' '}
              <span className="text-[#A8A69E]">{repositoryId}</span>
            </span>
          </span>
          <h3
            id="individual-shap-heading"
            className="mt-2 font-[var(--font-serif)] text-2xl text-[#F3F1E8] sm:text-3xl"
          >
            Why Was This Commit Classified as Risky?
          </h3>
          <p className="mt-1.5 max-w-2xl text-[13.5px] leading-relaxed text-[#A8A69E]">
            Inspect how individual features pushed a specific commit&apos;s predicted score above or
            below the decision threshold using live TreeSHAP attributions.
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSubmitSha(shaInput);
          }}
          className="flex flex-wrap items-center gap-2"
        >
          {recentCommits.length > 0 && (
            <select
              value={shaInput}
              onChange={(e) => {
                onChangeShaInput(e.target.value);
                onSubmitSha(e.target.value);
              }}
              aria-label="Choose commit for SHAP explanation"
              className="max-w-xs border border-[#31322C] bg-[#232420] px-2.5 py-2 font-[var(--font-mono-code)] text-[11.5px] text-[#F3F1E8] focus:border-[#C65E3D] focus:outline-none"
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
            onChange={(e) => onChangeShaInput(e.target.value)}
            placeholder="40-char commit SHA"
            aria-label="40-character commit SHA for SHAP"
            className="w-64 border border-[#31322C] bg-[#232420] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#F3F1E8] focus:border-[#C65E3D] focus:outline-none"
          />
          <EditorialButton type="submit" variant="primary" disabled={loading}>
            <Search className="h-3.5 w-3.5" />
            <span>{loading ? 'Explaining...' : 'Explain SHA'}</span>
          </EditorialButton>
        </form>
      </div>

      <div className="mt-6">
        {loading ? (
          <LoadingState label="Computing live TreeSHAP commit attribution..." />
        ) : error ? (
          <ErrorState
            title={formatApiError(error).title}
            description={formatApiError(error).message}
            onRetry={onRetry}
          />
        ) : !explanation ? (
          <EmptyState
            icon={Sparkles}
            eyebrow="Individual SHAP Unavailable"
            title="No individual commit SHAP explanation loaded"
            description="Select an indexed commit or enter a valid 40-character commit SHA to compute commit-specific attributions. Global feature importance is never substituted for individual commit SHAP values."
            statusLabel="Unavailable"
            plannedCapabilities={['Verifies SHAP additivity error against actual model prediction.']}
          />
        ) : (
          <div className="space-y-6">
            {/* Commit Identifier + Prediction Result + Score vs Threshold */}
            <div className="grid grid-cols-1 gap-3 border border-[#31322C] bg-[#232420] p-4 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-2 lg:grid-cols-5">
              <div className="sm:col-span-2">
                <span className="text-[9.5px] text-[#A8A69E] uppercase">Commit Identifier</span>
                <p className="mt-1 flex items-center gap-1.5 break-all font-[var(--font-mono-code)] text-[12px] text-[#F3F1E8]">
                  <GitCommit className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />
                  <span>{explanation.commit_sha}</span>
                </p>
                <p className="mt-1 text-[10px] text-[#A8A69E]">
                  Repository: {explanation.repository_id} · Model: {explanation.model_name}
                </p>
              </div>

              <div>
                <span className="text-[9.5px] text-[#A8A69E] uppercase">Prediction Result</span>
                <p
                  className="mt-1 font-[var(--font-serif)] text-xl"
                  style={{
                    color: RISK_TIER_COLORS[isElevated ? 'High' : 'Low'],
                  }}
                >
                  {predictionResultLabel}
                </p>
                <p className="mt-0.5 text-[10px] text-[#A8A69E]">
                  Cutoff {explanation.selected_threshold.toFixed(2)}
                </p>
              </div>

              <div>
                <span className="text-[9.5px] text-[#A8A69E] uppercase">Actual Model Score</span>
                <p className="mt-1 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
                  {(explanation.predicted_risk_probability * 100).toFixed(2)}%
                </p>
                <p className="mt-0.5 text-[10px] text-[#A8A69E]">
                  Raw score: {explanation.predicted_risk_probability.toFixed(4)}
                </p>
              </div>

              <div>
                <span className="text-[9.5px] text-[#A8A69E] uppercase">
                  Decision Threshold &amp; Base
                </span>
                <p className="mt-1 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
                  {explanation.selected_threshold.toFixed(2)}
                </p>
                <p className="mt-0.5 text-[10px] text-[#A8A69E]">
                  Base {(explanation.base_value * 100).toFixed(1)}% ·{' '}
                  {explanation.additivity_check.passed ? (
                    <span className="inline-flex items-center gap-1 text-[#8BB696]">
                      <CheckCircle2 className="inline h-3 w-3" />
                      Additivity OK ({explanation.additivity_check.additivity_abs_error})
                    </span>
                  ) : (
                    <span className="text-[#D99442]">Additivity Check Failed</span>
                  )}
                </p>
              </div>
            </div>

            {/* Plain-Language Directionality Legend & Diverging Visual Chart */}
            <div className="border border-[#31322C] bg-[#141512] p-4 sm:p-5">
              <div className="flex flex-col justify-between gap-3 border-b border-[#31322C] pb-3 sm:flex-row sm:items-center">
                <div>
                  <h4 className="font-[var(--font-mono-label)] text-[11px] tracking-[0.14em] text-[#F3F1E8] uppercase">
                    Positive vs. Negative Feature Contribution Balance
                  </h4>
                  <p className="mt-1 text-[13px] text-[#A8A69E]">
                    Positive contributions push the prediction toward the positive class, while
                    negative contributions push it away from that class.
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-4 font-[var(--font-mono-label)] text-[10.5px]">
                  <span className="inline-flex items-center gap-1.5 text-[#D95749]">
                    <span className="h-2.5 w-2.5 bg-[#D95749]" />
                    + Pushes Risk Up
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#8BB696]">
                    <span className="h-2.5 w-2.5 bg-[#8BB696]" />
                    − Pushes Risk Down
                  </span>
                </div>
              </div>

              {combinedContributors.length === 0 ? (
                <p className="py-4 text-[13px] text-[#A8A69E]">
                  No non-zero feature contributions were reported for this commit.
                </p>
              ) : (
                <div
                  className="mt-4 space-y-2.5"
                  role="region"
                  aria-label="Diverging SHAP feature contributions"
                >
                  {combinedContributors.map((c) => {
                    const isPositive = c.shap_value >= 0;
                    const barPct = Math.max(
                      6,
                      Math.round((Math.abs(c.shap_value) / maxAbsContribution) * 100),
                    );
                    const desc = getFeatureDescription(c.feature);
                    return (
                      <div
                        key={`viz-${c.feature}`}
                        className="grid grid-cols-1 items-center gap-2 border border-[#31322C]/70 bg-[#1B1C19] px-3 py-2 sm:grid-cols-12"
                        title={`${desc.label}: ${c.shap_value >= 0 ? '+' : ''}${c.shap_value.toFixed(4)}`}
                      >
                        <div className="min-w-0 sm:col-span-4">
                          <span className="block truncate text-[12.5px] font-medium text-[#F3F1E8]">
                            {desc.label}
                          </span>
                          <span className="block truncate font-[var(--font-mono-code)] text-[10.5px] text-[#77766F]">
                            {c.feature} = {c.raw_value === null ? 'null' : String(c.raw_value)}
                          </span>
                        </div>

                        {/* Zero-centered Diverging Bar */}
                        <div className="grid grid-cols-2 items-center gap-1 sm:col-span-6">
                          {/* Left side: negative contributions */}
                          <div className="flex h-3 justify-end bg-[#232420]">
                            {!isPositive && (
                              <div
                                className="h-full bg-[#8BB696]"
                                style={{ width: `${barPct}%` }}
                              />
                            )}
                          </div>
                          {/* Right side: positive contributions */}
                          <div className="flex h-3 justify-start bg-[#232420]">
                            {isPositive && (
                              <div
                                className="h-full bg-[#D95749]"
                                style={{ width: `${barPct}%` }}
                              />
                            )}
                          </div>
                        </div>

                        <div
                          className={`text-right font-[var(--font-mono-code)] text-[12px] font-medium sm:col-span-2 ${
                            isPositive ? 'text-[#D95749]' : 'text-[#8BB696]'
                          }`}
                        >
                          {isPositive ? '+' : ''}
                          {c.shap_value.toFixed(4)}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Detailed Risk-Increasing & Risk-Decreasing Lists */}
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <div className="border border-[#31322C] bg-[#232420] p-4">
                <h4 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#D95749] uppercase">
                  Features Increasing the Score
                </h4>
                {explanation.top_positive_contributors.length === 0 ? (
                  <p className="mt-3 text-[12.5px] text-[#A8A69E]">
                    No positive risk-increasing contributors reported.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-3 text-[12.5px]">
                    {explanation.top_positive_contributors.map((c) => {
                      const desc = getFeatureDescription(c.feature);
                      const isExpanded = expandedDetailFeature === `pos:${c.feature}`;
                      return (
                        <li key={c.feature} className="border-b border-[#31322C] pb-2.5">
                          <div className="flex items-start justify-between gap-2 font-[var(--font-mono-code)] text-[11.5px]">
                            <div>
                              <span className="font-sans text-[13px] font-medium text-[#F3F1E8]">
                                {desc.label}
                              </span>
                              <span className="mt-0.5 block text-[11px] text-[#A8A69E]">
                                {c.feature} ={' '}
                                {c.raw_value === null ? 'null' : String(c.raw_value)}
                              </span>
                            </div>
                            <span className="shrink-0 text-[#D95749]">
                              {c.shap_value >= 0 ? '+' : ''}
                              {c.shap_value.toFixed(4)}
                            </span>
                          </div>
                          <p className="mt-1 text-[#D8D4C8]">{c.statement}</p>
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedDetailFeature((prev) =>
                                prev === `pos:${c.feature}` ? null : `pos:${c.feature}`,
                              )
                            }
                            aria-expanded={isExpanded}
                            className="mt-1 inline-flex cursor-pointer items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase"
                          >
                            <span>What this feature measures</span>
                            <ChevronDown
                              className={`h-3 w-3 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                            />
                          </button>
                          {isExpanded && (
                            <p className="mt-1 border-l-2 border-[#C65E3D] pl-2.5 text-[12px] text-[#A8A69E]">
                              {desc.description}
                            </p>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>

              <div className="border border-[#31322C] bg-[#232420] p-4">
                <h4 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#8BB696] uppercase">
                  Features Decreasing the Score
                </h4>
                {explanation.top_negative_contributors.length === 0 ? (
                  <p className="mt-3 text-[12.5px] text-[#A8A69E]">
                    No negative risk-reducing contributors reported.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-3 text-[12.5px]">
                    {explanation.top_negative_contributors.map((c) => {
                      const desc = getFeatureDescription(c.feature);
                      const isExpanded = expandedDetailFeature === `neg:${c.feature}`;
                      return (
                        <li key={c.feature} className="border-b border-[#31322C] pb-2.5">
                          <div className="flex items-start justify-between gap-2 font-[var(--font-mono-code)] text-[11.5px]">
                            <div>
                              <span className="font-sans text-[13px] font-medium text-[#F3F1E8]">
                                {desc.label}
                              </span>
                              <span className="mt-0.5 block text-[11px] text-[#A8A69E]">
                                {c.feature} ={' '}
                                {c.raw_value === null ? 'null' : String(c.raw_value)}
                              </span>
                            </div>
                            <span className="shrink-0 text-[#8BB696]">
                              {c.shap_value.toFixed(4)}
                            </span>
                          </div>
                          <p className="mt-1 text-[#D8D4C8]">{c.statement}</p>
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedDetailFeature((prev) =>
                                prev === `neg:${c.feature}` ? null : `neg:${c.feature}`,
                              )
                            }
                            aria-expanded={isExpanded}
                            className="mt-1 inline-flex cursor-pointer items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase"
                          >
                            <span>What this feature measures</span>
                            <ChevronDown
                              className={`h-3 w-3 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                            />
                          </button>
                          {isExpanded && (
                            <p className="mt-1 border-l-2 border-[#C65E3D] pl-2.5 text-[12px] text-[#A8A69E]">
                              {desc.description}
                            </p>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>

            {explanation.domain_warning && (
              <p
                role="note"
                className="border border-[#D99442]/45 bg-[#D99442]/12 px-4 py-3 text-[12px] text-[#F3F1E8]"
              >
                <strong>Experimental Repository Warning:</strong> {explanation.domain_warning}
              </p>
            )}

            <p className="border border-[#31322C] bg-[#232420] px-4 py-3 text-[12px] text-[#A8A69E]">
              {explanation.explanation_summary.disclaimer}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
