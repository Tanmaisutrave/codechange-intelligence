import { CheckCircle2, Code2, FlaskConical, Layers, ShieldCheck } from 'lucide-react';
import type { CrossLanguageEvaluationResponse } from '../../types/api';
import { EmptyState } from './EmptyState';

interface Props {
  data: CrossLanguageEvaluationResponse | null;
  loading: boolean;
}

function fmt(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return v.toFixed(digits);
}

function pct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${(v * 100).toFixed(digits)}%`;
}

export function CrossLanguageRobustnessSection({ data, loading }: Props) {
  if (loading && !data) {
    return (
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-6">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
          Phase 8.12 · Cross-Language Robustness
        </span>
        <p className="mt-2 text-[13.5px] text-[#5C5B55]">
          Loading cross-language feature-set ablations, parser coverage, and robustness results...
        </p>
      </section>
    );
  }

  if (!data || !data.available) {
    return (
      <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-6">
        <div className="border-b border-[#D8D4C8] pb-3.5">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Phase 8.12 · Cross-Language Feature Engineering
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Cross-Language Robustness
          </h2>
        </div>
        <div className="mt-4">
          <EmptyState
            icon={Code2}
            eyebrow="Phase 8.12 · Experimental"
            statusLabel="Not Generated"
            title="Cross-language robustness artifacts unavailable"
            description={
              data?.message ??
              'No Phase 8.12 experimental results exist yet under artifacts/experiments/phase_8_12.'
            }
            plannedCapabilities={[
              '18-language commit & file classification + parser capability tracking',
              'Feature Set A vs Language-Agnostic Set B vs Language-Aware Set C comparison',
              'Missingness indicator & imputation ablation diagnostics (Set D1–D6)',
              'Python ↔ TypeScript transfer, LORO, prediction distributions & SHAP stability',
            ]}
          />
        </div>
      </section>
    );
  }

  const schemas = Object.entries(data.feature_schemas ?? {});
  const parsers = Object.entries(data.parser_capabilities ?? {});
  const ablations = data.missing_feature_ablation?.evaluations ?? [];
  const honoAblations = ablations.filter((r) => r.target_repository === 'hono');
  const xlTransfers = (data.cross_language_transfer_and_loro?.evaluations ?? []).filter(
    (r) =>
      r.model_name === 'random_forest' &&
      [
        'py_fastapi_to_ts_hono',
        'py_cohort_to_ts_hono',
        'ts_hono_to_py_fastapi',
        'loro_excl_hono',
        'loro_excl_fastapi',
        'diagnostic_fastapi_to_click',
      ].includes(r.direction),
  );
  const perLangEntries = Object.entries(data.per_language_summary ?? {});
  const shapSchemas = Object.entries(data.shap_stability?.schemas ?? {});
  const registryModels = data.experimental_registry?.models ?? [];

  return (
    <section
      aria-label="Cross-Language Robustness"
      className="space-y-6 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      {/* Header + Production Isolation Badges */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#D8D4C8] pb-4">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <Code2 className="h-3.5 w-3.5" />
            <span>Phase 8.12 · Cross-Language Feature Engineering</span>
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Cross-Language Robustness
          </h2>
          <p className="mt-1 text-[13px] text-[#5C5B55]">
            Retrained experimental cross-language evaluation across language-agnostic and parser-aware schemas.
            Production inference remains pinned to FastAPI {data.production_default_model} (threshold{' '}
            {data.production_threshold.toFixed(2)}).
          </p>
        </div>

        <div className="flex flex-wrap gap-2 font-[var(--font-mono-label)] text-[10px] uppercase">
          <span className="border border-[#72947B]/45 bg-[#72947B]/12 px-2.5 py-1 text-[#4B6B54]">
            Production Model: {data.production_default_model} ({data.production_threshold.toFixed(2)})
          </span>
          <span className="border border-[#D99442]/50 bg-[#D99442]/12 px-2.5 py-1 text-[#8A5A1A]">
            Experimental Only · Auto-Promote Off
          </span>
          {data.baseline_integrity?.all_baseline_sha256_preserved && (
            <span className="inline-flex items-center gap-1 border border-[#72947B]/45 bg-[#72947B]/12 px-2.5 py-1 text-[#4B6B54]">
              <ShieldCheck className="h-3 w-3" />
              SHA-256 Verified
            </span>
          )}
        </div>
      </div>

      {/* Supported Languages + Structural Parser Coverage + Schemas */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4 lg:col-span-6">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Supported Languages ({data.supported_languages.length}) &amp; Structural Parser Availability
          </span>
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {data.supported_languages.map((lang) => (
              <span
                key={lang}
                className="border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-0.5 font-[var(--font-mono-code)] text-[10.5px] text-[#191A17]"
              >
                {lang}
              </span>
            ))}
          </div>
          {parsers.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-2 border-t border-[#D8D4C8] pt-3 text-[11.5px]">
              {parsers.map(([lang, info]) => (
                <div key={lang} className="flex items-center justify-between gap-2">
                  <span className="font-medium text-[#191A17]">{lang}</span>
                  <span
                    className={`font-[var(--font-mono-code)] text-[10.5px] ${
                      info.available ? 'text-[#4B6B54]' : 'text-[#8A5A1A]'
                    }`}
                  >
                    {info.available ? `${info.parser_name}` : 'Unavailable (Null AST)'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4 lg:col-span-6">
          <span className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            <Layers className="h-3.5 w-3.5" />
            <span>Versioned Schemas &amp; Dataset Structural Coverage</span>
          </span>
          <div className="mt-2.5 space-y-2 text-[12px]">
            {schemas.map(([sid, meta]) => (
              <div key={sid} className="flex items-baseline justify-between gap-2 border-b border-[#D8D4C8] pb-1.5 last:border-b-0">
                <span className="font-[var(--font-mono-code)] font-semibold text-[#191A17]">
                  {sid} ({meta.feature_count})
                </span>
                <span className="text-right text-[11px] text-[#5C5B55]">{meta.description}</span>
              </div>
            ))}
          </div>
          {data.dataset_summary.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-2 border-t border-[#D8D4C8] pt-2.5 text-[11px] sm:grid-cols-4">
              {data.dataset_summary.map((ds) => (
                <div key={ds.repository_id} className="border border-[#D8D4C8] bg-[#F3F1E8] p-2 font-[var(--font-mono-code)]">
                  <p className="font-semibold text-[#191A17]">{ds.repository_id}</p>
                  <p className="text-[#5C5B55]">Struct Cov: {pct(ds.structural_commit_coverage_ratio)}</p>
                  <p className="text-[#77766F]">Errs: {ds.commits_with_parse_errors}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Missing-Feature Robustness Ablation on TypeScript Target (Hono) */}
      {honoAblations.length > 0 && (
        <div className="space-y-3 border-t border-[#D8D4C8] pt-5">
          <div>
            <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
              Missing-Feature Robustness &amp; Prediction Distribution (Python FastAPI -&gt; TypeScript Hono, Retrained Experimental RF)
            </h3>
            <p className="mt-1 text-[12px] text-[#5C5B55]">
              Isolates how missingness indicators, dropping Python AST, language-agnostic Set B, parser-aware Set C, and within-language imputation change risk probability distributions and recall on Hono (9.37% prevalence).
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#77766F] uppercase">
                  <th className="py-2 pr-3">Ablation Variant</th>
                  <th className="py-2 pr-3">Feat</th>
                  <th className="py-2 pr-3">Miss Rate</th>
                  <th className="py-2 pr-3">Mean / Med P</th>
                  <th className="py-2 pr-3">Pos Pred Rate</th>
                  <th className="py-2 pr-3">PR-AUC</th>
                  <th className="py-2 pr-3">ROC-AUC</th>
                  <th className="py-2 pr-3">Recall / Prec</th>
                  <th className="py-2">Brier</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {honoAblations.map((row) => (
                  <tr key={row.variant}>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)] font-medium text-[#191A17]">
                      {row.variant}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">{row.feature_count}</td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {pct(row.test_mean_missing_rate)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.prediction_distribution.mean_prob, 3)} /{' '}
                      {fmt(row.prediction_distribution.median_prob, 3)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {pct(row.prediction_distribution.positive_prediction_rate)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.pr_auc)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.roc_auc)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.recall, 2)} / {fmt(row.metrics.precision, 2)}
                    </td>
                    <td className="py-2 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.brier_score, 4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Cross-Language Transfer & LORO Comparison + Frozen vs Retrained Distinction */}
      {xlTransfers.length > 0 && (
        <div className="space-y-3 border-t border-[#D8D4C8] pt-5">
          <h3 className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Cross-Language Transfer &amp; LORO Comparison (Retrained Experimental RF across Schemas A, B, C)
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[12px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.1em] text-[#77766F] uppercase">
                  <th className="py-2 pr-3">Direction (Train -&gt; Target)</th>
                  <th className="py-2 pr-3">Schema</th>
                  <th className="py-2 pr-3">Target Lang (Prev)</th>
                  <th className="py-2 pr-3">PR-AUC</th>
                  <th className="py-2 pr-3">ROC-AUC</th>
                  <th className="py-2 pr-3">Recall / Prec</th>
                  <th className="py-2 pr-3">F1 / F0.5</th>
                  <th className="py-2">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {xlTransfers.map((row) => (
                  <tr
                    key={`${row.direction}-${row.schema_id}`}
                    className={row.diagnostic_only ? 'bg-[#D99442]/10' : ''}
                  >
                    <td className="py-2 pr-3 font-medium text-[#191A17]">
                      {row.training_repositories.join('+')} -&gt; {row.target_repository}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">{row.schema_id}</td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {row.target_language} ({pct(row.target_prevalence)})
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">{fmt(row.metrics.pr_auc)}</td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">{fmt(row.metrics.roc_auc)}</td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.recall, 2)} / {fmt(row.metrics.precision, 2)}
                    </td>
                    <td className="py-2 pr-3 font-[var(--font-mono-code)]">
                      {fmt(row.metrics.f1_score, 2)} / {fmt(row.metrics.f05_score, 2)}
                    </td>
                    <td className="py-2 text-[11px] text-[#5C5B55]">
                      {row.diagnostic_only ? (
                        <span className="text-[#8A5A1A]">{row.diagnostic_note}</span>
                      ) : (
                        `Thr ${fmt(row.frozen_threshold, 2)} · Mean P ${fmt(row.prediction_distribution.mean_prob, 3)}`
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Per-Language Performance & SHAP Cross-Language Stability */}
      <div className="grid grid-cols-1 gap-6 border-t border-[#D8D4C8] pt-5 lg:grid-cols-2">
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Per-Language Summary (Excluding Sparse-Positive Click)
          </span>
          <div className="mt-2.5 space-y-3 text-[12px]">
            {perLangEntries.map(([lang, items]) => {
              const bestPr = items.reduce(
                (best, cur) => ((cur.pr_auc ?? -1) > (best.pr_auc ?? -1) ? cur : best),
                items[0],
              );
              const setBRows = items.filter((i) => i.schema_id === 'lang_agnostic_v1');
              const setCRows = items.filter((i) => i.schema_id === 'lang_aware_v1');
              return (
                <div key={lang} className="border border-[#D8D4C8] bg-[#F3F1E8] p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#191A17]">{lang}</span>
                    {bestPr && (
                      <span className="font-[var(--font-mono-code)] text-[11px] text-[#4B6B54]">
                        Best Transfer PR-AUC: {fmt(bestPr.pr_auc)} ({bestPr.schema_id})
                      </span>
                    )}
                  </div>
                  <p className="mt-1 font-[var(--font-mono-code)] text-[11px] text-[#5C5B55]">
                    Set B runs: {setBRows.length} · Set C runs: {setCRows.length} · Avg Mean P (Set C):{' '}
                    {fmt(
                      setCRows.reduce((s, r) => s + r.mean_prob, 0) / Math.max(1, setCRows.length),
                      3,
                    )}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        <div className="border border-[#31322C] bg-[#1B1C19] p-4 text-[#F3F1E8]">
          <span className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#8BB696] uppercase">
            <FlaskConical className="h-3.5 w-3.5" />
            <span>SHAP Feature Stability &amp; Indicator Share Across Languages</span>
          </span>
          <div className="mt-2.5 space-y-3 text-[12px]">
            {shapSchemas.map(([schId, detail]) => (
              <div key={schId} className="border-b border-[#31322C] pb-2.5 last:border-b-0 last:pb-0">
                <p className="font-[var(--font-mono-code)] font-semibold text-[#C65E3D]">{schId}</p>
                <div className="mt-1 space-y-1">
                  {detail.comparisons_vs_fastapi.map((cmp) => (
                    <div key={cmp.repository_id} className="flex items-center justify-between text-[11.5px]">
                      <span>vs {cmp.repository_id} ({cmp.target_language})</span>
                      <span className="font-[var(--font-mono-code)] text-[#A8A69E]">
                        ρ = {fmt(cmp.spearman_rank_correlation, 3)} · Top10: {cmp.top10_overlap_count}/10
                      </span>
                    </div>
                  ))}
                  {detail.per_repository.hono && (
                    <p className="text-[11px] text-[#A8A69E]">
                      Hono missingness-indicator SHAP share:{' '}
                      {pct(detail.per_repository.hono.missingness_indicator_abs_share)}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Experimental Registry */}
      {registryModels.length > 0 && (
        <div className="border-t border-[#D8D4C8] pt-4">
          <h3 className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            <CheckCircle2 className="h-3.5 w-3.5 text-[#72947B]" />
            <span>Phase 8.12 Experimental Model Registry ({registryModels.length} isolated models)</span>
          </h3>
          <div className="mt-2 grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
            {registryModels.slice(0, 6).map((m) => (
              <div key={m.model_id} className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-2.5 font-[var(--font-mono-code)] text-[11px]">
                <p className="truncate font-semibold text-[#191A17]">{m.model_id}</p>
                <p className="mt-0.5 text-[#5C5B55]">
                  Train: {m.training_repositories.join(', ')} · Prod Default:{' '}
                  {m.is_production_default ? 'Yes' : 'No'}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
