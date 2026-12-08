import { AlertTriangle, FlaskConical, GitCompare, ShieldAlert } from 'lucide-react';
import type { CrossRepoEvaluationResponse } from '../../types/api';
import { EmptyState } from './EmptyState';

interface Props {
  data: CrossRepoEvaluationResponse | null;
  loading: boolean;
}

function fmt(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return v.toFixed(digits);
}

function pct(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${(v * 100).toFixed(digits)}%`;
}

export function CrossRepoGeneralizationSection({ data, loading }: Props) {
  if (loading && !data) {
    return (
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-6">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
          Cross-Repository Generalization Study
        </span>
        <p className="mt-2 text-[13.5px] text-[#5C5B55]">
          Loading cross-repository evaluation, LORO, calibration, and domain-shift diagnostics...
        </p>
      </section>
    );
  }

  if (!data || !data.available) {
    return (
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-6">
        <div className="border-b border-[#D8D4C8] pb-3.5">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Phase 8.11 · Cross-Repository Generalization
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Cross-Repository Validation &amp; Domain Shift
          </h2>
        </div>
        <div className="mt-4">
          <EmptyState
            icon={GitCompare}
            eyebrow="Phase 8.11 · Multi-Repo"
            statusLabel="Not Generated"
            title="Cross-repository evaluation artifacts unavailable"
            description={
              data?.message ??
              'No cross-repository experimental benchmark has been saved in artifacts/experiments yet.'
            }
            plannedCapabilities={[
              'Within-repository chronological temporal evaluation',
              'Frozen FastAPI cross-repository transfer benchmark',
              'Leave-One-Repository-Out (LORO) validation & calibration diagnostics',
              'Domain shift KS tests & TreeSHAP attribution rank stability',
            ]}
          />
        </div>
      </section>
    );
  }

  const withinByRepo = new Map(
    data.within_repository_temporal.map((item) => [item.repository_id, item]),
  );
  const transferRepos = data.cross_repository_frozen_transfer?.repositories ?? [];
  const loroFolds = data.leave_one_repository_out?.folds ?? [];
  const shiftRepos = data.domain_shift_analysis?.repositories ?? [];
  const shapComps = data.shap_stability_analysis?.comparisons ?? [];
  const calEvals = Object.entries(data.calibration_analysis?.evaluations ?? {});
  const registryModels = data.experimental_registry?.models ?? [];

  return (
    <section
      aria-label="Cross-Repository Generalization & Validation"
      className="space-y-6 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#D8D4C8] pb-4">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <GitCompare className="h-3.5 w-3.5" />
            <span>Phase 8.11 · Multi-Repository Generalization</span>
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Cross-Repository Validation, LORO &amp; Domain Shift
          </h2>
          <p className="mt-1 text-[13px] text-[#5C5B55]">
            Strict separation between the production model ({data.production_default_model}, FastAPI-only)
            and experimental cross-repository benchmarks.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 font-[var(--font-mono-label)] text-[10px] uppercase">
          <span className="border border-[#72947B]/45 bg-[#72947B]/12 px-2.5 py-1 text-[#4B6B54]">
            Prod Default: {data.production_default_model}
          </span>
          <span className="border border-[#D99442]/50 bg-[#D99442]/12 px-2.5 py-1 text-[#8A5A1A]">
            Auto-Promote: {data.auto_promote_experimental ? 'Enabled' : 'Disabled (Experimental)'}
          </span>
        </div>
      </div>

      {/* Within-Repo vs Frozen Transfer Comparison */}
      <div className="space-y-3">
        <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
          Within-Repository Chronological vs. Frozen FastAPI Transfer (Zero Retrain)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[12.5px]">
            <thead>
              <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.11em] text-[#77766F] uppercase">
                <th className="py-2 pr-3">Repository</th>
                <th className="py-2 pr-3">Prevalence (Pos / Elig)</th>
                <th className="py-2 pr-3">Within-Repo RF PR-AUC</th>
                <th className="py-2 pr-3">Within-Repo RF ROC-AUC</th>
                <th className="py-2 pr-3">Transfer RF PR-AUC</th>
                <th className="py-2 pr-3">Transfer RF ROC-AUC</th>
                <th className="py-2 pr-3">Transfer Recall / Prec</th>
                <th className="py-2">Evaluation Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#D8D4C8]">
              {['fastapi', ...transferRepos.map((r) => r.repository_id)].map((repoId) => {
                const within = withinByRepo.get(repoId);
                const transfer = transferRepos.find((r) => r.repository_id === repoId);
                const withinRf = within?.models.find((m) => m.name === 'random_forest');
                const transRf = transfer?.models.find((m) => m.name === 'random_forest');
                const summary = within?.dataset_summary;
                const posCount = transfer?.positive_count ?? summary?.positive_count ?? 0;
                const eligCount =
                  transfer !== undefined
                    ? transfer.positive_count + transfer.negative_count
                    : summary?.eligible_count ?? 0;
                const prevalence = transfer?.positive_prevalence ?? summary?.positive_prevalence;

                return (
                  <tr key={repoId} className={repoId === 'fastapi' ? 'bg-[#EAE7DC]/55' : ''}>
                    <td className="py-2.5 pr-3 font-medium text-[#191A17]">{repoId}</td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {pct(prevalence)} ({posCount}/{eligCount})
                    </td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {withinRf ? fmt(withinRf.test_metrics.pr_auc) : 'Insufficient Pos'}
                    </td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {withinRf ? fmt(withinRf.test_metrics.roc_auc) : '—'}
                    </td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {repoId === 'fastapi' ? 'Baseline Source' : fmt(transRf?.metrics.pr_auc)}
                    </td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {repoId === 'fastapi' ? 'Baseline Source' : fmt(transRf?.metrics.roc_auc)}
                    </td>
                    <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                      {repoId === 'fastapi'
                        ? `${fmt(withinRf?.test_metrics.recall, 2)} / ${fmt(withinRf?.test_metrics.precision, 2)}`
                        : `${fmt(transRf?.metrics.recall, 2)} / ${fmt(transRf?.metrics.precision, 2)}`}
                    </td>
                    <td className="py-2.5 text-[11.5px] text-[#5C5B55]">
                      {transfer?.sparse_positive_warning ? (
                        <span className="inline-flex items-center gap-1 text-[#8A5A1A]">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                          {transfer.sparse_positive_warning}
                        </span>
                      ) : within?.status === 'evaluated' ? (
                        'Supervised Eligible'
                      ) : (
                        within?.status ?? 'Transfer Only'
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* LORO Results */}
      {loroFolds.length > 0 && (
        <div className="space-y-3 border-t border-[#D8D4C8] pt-5">
          <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Leave-One-Repository-Out (LORO) Generalization Folds
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.11em] text-[#77766F] uppercase">
                  <th className="py-2 pr-3">Held-Out Repo</th>
                  <th className="py-2 pr-3">Trained On</th>
                  <th className="py-2 pr-3">Val Winner</th>
                  <th className="py-2 pr-3">Held-Out PR-AUC</th>
                  <th className="py-2 pr-3">Held-Out ROC-AUC</th>
                  <th className="py-2 pr-3">Recall / Prec</th>
                  <th className="py-2">Threshold</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {loroFolds.map((fold) => {
                  const winner =
                    fold.models.find((m) => m.name === fold.selected_on_validation_model) ??
                    fold.models[0];
                  return (
                    <tr key={fold.held_out_repository}>
                      <td className="py-2.5 pr-3 font-medium text-[#191A17]">
                        {fold.held_out_repository} ({fold.held_out_positives}/{fold.held_out_samples})
                      </td>
                      <td className="py-2.5 pr-3 font-[var(--font-mono-code)] text-[11.5px]">
                        {fold.training_repositories.join(' + ')}
                      </td>
                      <td className="py-2.5 pr-3">{winner?.display_name ?? fold.selected_on_validation_model}</td>
                      <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                        {fmt(winner?.held_out_metrics.pr_auc)}
                      </td>
                      <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                        {fmt(winner?.held_out_metrics.roc_auc)}
                      </td>
                      <td className="py-2.5 pr-3 font-[var(--font-mono-code)]">
                        {fmt(winner?.held_out_metrics.recall, 2)} /{' '}
                        {fmt(winner?.held_out_metrics.precision, 2)}
                      </td>
                      <td className="py-2.5 font-[var(--font-mono-code)]">
                        {fmt(winner?.frozen_threshold, 2)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Calibration + Domain Shift + SHAP Stability */}
      <div className="grid grid-cols-1 gap-6 border-t border-[#D8D4C8] pt-5 lg:grid-cols-2">
        {/* Calibration */}
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Probability Calibration Diagnostics (Uncalibrated vs Experimental Platt/Isotonic)
          </span>
          <p className="mt-1.5 text-[12px] text-[#5C5B55]">
            {data.calibration_analysis?.calibration_caveat ??
              'Production Random Forest outputs uncalibrated class-weighted tree vote proportions.'}
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full border-collapse text-left text-[11.5px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[9.5px] text-[#77766F] uppercase">
                  <th className="py-1.5 pr-2">Eval Set</th>
                  <th className="py-1.5 pr-2">Raw Brier / ECE</th>
                  <th className="py-1.5 pr-2">Platt Brier / ECE</th>
                  <th className="py-1.5">Obs vs Raw Mean P</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {calEvals.map(([key, row]) => (
                  <tr key={key}>
                    <td className="py-1.5 pr-2 font-medium text-[#191A17]">{key}</td>
                    <td className="py-1.5 pr-2 font-[var(--font-mono-code)]">
                      {fmt(row.uncalibrated.brier_score, 4)} /{' '}
                      {fmt(row.uncalibrated.mean_abs_bin_error, 3)}
                    </td>
                    <td className="py-1.5 pr-2 font-[var(--font-mono-code)]">
                      {fmt(row.platt_sigmoid.brier_score, 4)} /{' '}
                      {fmt(row.platt_sigmoid.mean_abs_bin_error, 3)}
                    </td>
                    <td className="py-1.5 font-[var(--font-mono-code)]">
                      {pct(row.uncalibrated.observed_positive_rate)} vs{' '}
                      {pct(row.uncalibrated.mean_predicted_prob)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Domain Shift & SHAP Stability */}
        <div className="space-y-4">
          <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4">
            <span className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#8A5A1A] uppercase">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>Domain Shift &amp; AST Feature Availability</span>
            </span>
            <div className="mt-2.5 space-y-2 text-[12px]">
              {shiftRepos.map((sr) => (
                <div
                  key={sr.repository_id}
                  className="border-b border-[#D8D4C8] pb-2 last:border-b-0 last:pb-0"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-[#191A17]">{sr.repository_id}</span>
                    <span className="font-[var(--font-mono-code)] text-[11px] text-[#5C5B55]">
                      KS&gt;=0.30: {pct(sr.shifted_feature_fraction_ks_ge_0_30, 1)} · Py-AST:{' '}
                      {pct(sr.python_ast_coverage_external, 1)} (vs{' '}
                      {pct(sr.python_ast_coverage_base, 1)})
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[#77766F]">
                    Top drifted: {sr.top_drifted_features.slice(0, 3).map((d) => d.feature).join(', ')}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="border border-[#31322C] bg-[#1B1C19] p-4 text-[#F3F1E8]">
            <span className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#8BB696] uppercase">
              <FlaskConical className="h-3.5 w-3.5" />
              <span>TreeSHAP Attribution Rank Stability vs FastAPI</span>
            </span>
            <div className="mt-2.5 space-y-2 text-[12px]">
              {shapComps.map((sc) => (
                <div
                  key={sc.repository_id}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-1.5 last:border-b-0 last:pb-0"
                >
                  <span className="font-medium">{sc.repository_id}</span>
                  <span className="font-[var(--font-mono-code)] text-[11px] text-[#A8A69E]">
                    Spearman ρ = {fmt(sc.spearman_rank_correlation, 3)} · Top-10 Overlap:{' '}
                    {sc.top10_overlap_count}/10
                  </span>
                </div>
              ))}
            </div>
            {data.shap_stability_analysis?.disclaimer && (
              <p className="mt-2 text-[11px] text-[#A8A69E]">
                {data.shap_stability_analysis.disclaimer}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Experimental Registry */}
      {registryModels.length > 0 && (
        <div className="border-t border-[#D8D4C8] pt-4">
          <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Experimental Model Registry (Isolated Under artifacts/experiments — Never Promoted Automatically)
          </h3>
          <div className="mt-2.5 grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
            {registryModels.map((rm) => (
              <div
                key={rm.model_id}
                className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-3 font-[var(--font-mono-code)] text-[11px]"
              >
                <p className="truncate font-semibold text-[#191A17]">{rm.model_id}</p>
                <p className="mt-1 text-[#5C5B55]">
                  {rm.validation_strategy} · cal: {rm.calibration_status}
                </p>
                <p className="mt-0.5 text-[#77766F]">
                  Train: {rm.training_repositories.join(', ')} · Prod Default:{' '}
                  {rm.is_production_default ? 'Yes' : 'No'}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
