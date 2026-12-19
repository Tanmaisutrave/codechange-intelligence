import { Check, Copy, Eye, GitCommit, Repeat, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type {
  HistoryRecordItem,
  RepositorySummaryItem,
  RiskCategory,
} from '../../types/api';

interface HistoryTableProps {
  records: HistoryRecordItem[];
  selectedAnalysisId: string | null;
  onSelectRecord: (record: HistoryRecordItem) => void;
  repositories: RepositorySummaryItem[];
  onActivateRepository: (repositoryId: string) => void;
  refreshing?: boolean;
}

const TIER_BADGE_STYLES: Record<
  RiskCategory,
  { color: string; bg: string; border: string; bar: string }
> = {
  Critical: {
    color: '#A1261E',
    bg: 'rgba(217, 87, 73, 0.14)',
    border: 'rgba(217, 87, 73, 0.55)',
    bar: '#D95749',
  },
  High: {
    color: '#B83A2D',
    bg: 'rgba(184, 58, 45, 0.12)',
    border: 'rgba(184, 58, 45, 0.55)',
    bar: '#C94436',
  },
  Medium: {
    color: '#9A5F10',
    bg: 'rgba(217, 148, 66, 0.15)',
    border: 'rgba(217, 148, 66, 0.55)',
    bar: '#D99442',
  },
  Low: {
    color: '#2F6240',
    bg: 'rgba(114, 148, 123, 0.16)',
    border: 'rgba(114, 148, 123, 0.55)',
    bar: '#5D8A6B',
  },
};

function formatUtcTimestamp(iso: string): string {
  if (!iso) return 'Unknown timestamp';
  return `${iso.slice(0, 19).replace('T', ' ')} UTC`;
}

export function HistoryTable({
  records,
  selectedAnalysisId,
  onSelectRecord,
  repositories,
  onActivateRepository,
  refreshing = false,
}: HistoryTableProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const repoById = new Map(repositories.map((r) => [r.repository_id, r]));
  const commitCounts = new Map<string, number>();
  for (const rec of records) {
    const key = rec.commit_sha.toLowerCase();
    commitCounts.set(key, (commitCounts.get(key) ?? 0) + 1);
  }

  const handleCopySha = async (analysisId: string, fullSha: string) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(fullSha);
      }
      setCopiedId(analysisId);
      window.setTimeout(() => {
        setCopiedId((prev) => (prev === analysisId ? null : prev));
      }, 1500);
    } catch {
      setCopiedId(null);
    }
  };

  return (
    <section
      aria-label="Analysis history ledger"
      className={`border border-[#D8D4C8] bg-[#F3F1E8] transition-opacity ${
        refreshing ? 'opacity-75' : 'opacity-100'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] bg-[#EAE7DC]/45 px-4 py-2.5">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
          Persisted Analysis Events · Page Slice ({records.length})
        </span>
        <span
          className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]"
          title="The production Random Forest model outputs uncalibrated tree-vote probabilities; these scores reflect risk likelihood relative to the decision threshold, not guaranteed bug probability or accuracy."
        >
          Model scores are uncalibrated probabilities · Not proof of defect
        </span>
      </div>

      {/* Desktop Table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left text-[13px]">
          <thead>
            <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
              <th className="py-3 pr-4 pl-5">Analyzed At</th>
              <th className="py-3 pr-4">Repository</th>
              <th className="py-3 pr-4">Commit</th>
              <th className="py-3 pr-4">Commit Message</th>
              <th className="py-3 pr-4">Predicted Probability</th>
              <th className="py-3 pr-4">Risk Tier</th>
              <th className="py-3 pr-4">Model</th>
              <th className="py-3 pr-5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D4C8]">
            {records.map((rec) => {
              const tier = TIER_BADGE_STYLES[rec.risk_category];
              const pct = Math.max(0, Math.min(100, rec.risk_probability * 100));
              const repeatCount = commitCounts.get(rec.commit_sha.toLowerCase()) ?? 1;
              const repoMeta = repoById.get(rec.repository_id);
              const repoAvailable =
                Boolean(repoMeta) && (repoMeta?.indexing_status ?? 'ready') === 'ready';
              const isSelected = selectedAnalysisId === rec.analysis_id;
              const repoDisplay =
                rec.repository_name || repoMeta?.full_name || rec.repository_id;

              return (
                <tr
                  key={rec.analysis_id}
                  onClick={() => onSelectRecord(rec)}
                  className={`cursor-pointer transition-colors ${
                    isSelected
                      ? 'bg-[#EAE7DC]/80'
                      : 'hover:bg-[#EAE7DC]/40'
                  }`}
                >
                  <td className="py-3 pr-4 pl-5 align-top font-[var(--font-mono-code)] text-[11.5px] whitespace-nowrap text-[#77766F]">
                    <div>{formatUtcTimestamp(rec.analyzed_at_utc)}</div>
                    <div className="mt-0.5 text-[10px] text-[#77766F]/80">
                      {rec.analysis_id}
                    </div>
                  </td>

                  <td className="py-3 pr-4 align-top">
                    <div className="font-[var(--font-mono-label)] text-[11.5px] font-medium text-[#191A17]">
                      {repoDisplay}
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      <span
                        className={`border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9px] uppercase ${
                          rec.is_external_repository
                            ? 'border-[#D99442]/50 bg-[#D99442]/12 text-[#8F5914]'
                            : 'border-[#D8D4C8] bg-[#EAE7DC] text-[#56554E]'
                        }`}
                      >
                        {rec.is_external_repository ? 'External' : 'Baseline'}
                      </span>
                      {!repoAvailable && (
                        <span className="border border-[#D8D4C8] bg-[#EAE7DC]/60 px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9px] text-[#77766F] uppercase">
                          Repo unavailable
                        </span>
                      )}
                    </div>
                  </td>

                  <td
                    className="py-3 pr-4 align-top"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <div className="flex items-center gap-1.5">
                      <span className="font-[var(--font-mono-code)] text-[12px] text-[#C65E3D]">
                        {rec.short_sha}
                      </span>
                      <button
                        type="button"
                        onClick={() => void handleCopySha(rec.analysis_id, rec.commit_sha)}
                        aria-label={`Copy full commit SHA ${rec.commit_sha}`}
                        title="Copy full commit SHA"
                        className="inline-flex cursor-pointer items-center border border-[#D8D4C8] bg-[#F3F1E8] p-1 text-[#77766F] hover:border-[#C65E3D] hover:text-[#191A17]"
                      >
                        {copiedId === rec.analysis_id ? (
                          <Check className="h-3 w-3 text-[#2F6240]" />
                        ) : (
                          <Copy className="h-3 w-3" />
                        )}
                      </button>
                    </div>
                    {repeatCount > 1 && (
                      <div className="mt-1 inline-flex items-center gap-1 border border-[#D8D4C8] bg-[#EAE7DC]/70 px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#56554E]">
                        <Repeat className="h-2.5 w-2.5 text-[#C65E3D]" />
                        <span>{repeatCount}x on commit</span>
                      </div>
                    )}
                  </td>

                  <td className="max-w-[230px] py-3 pr-4 align-top text-[#191A17]">
                    <p
                      className="truncate text-[13px]"
                      title={rec.message_headline || '(no commit message)'}
                    >
                      {rec.message_headline || '(no commit message)'}
                    </p>
                    <p className="mt-0.5 font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                      {rec.author_name}
                    </p>
                  </td>

                  <td className="py-3 pr-4 align-top">
                    <div className="flex items-center gap-2">
                      <span className="font-[var(--font-mono-code)] text-[12.5px] font-medium text-[#191A17]">
                        {pct.toFixed(1)}%
                      </span>
                      <span
                        className="font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]"
                        title="Uncalibrated model probability relative to threshold"
                      >
                        {rec.probability_calibrated ? 'Calibrated' : 'Uncalibrated'}
                      </span>
                    </div>
                    <div
                      aria-hidden="true"
                      className="mt-1.5 h-1.5 w-24 bg-[#D8D4C8]"
                    >
                      <div
                        className="h-full"
                        style={{
                          width: `${pct}%`,
                          backgroundColor: tier.bar,
                        }}
                      />
                    </div>
                  </td>

                  <td className="py-3 pr-4 align-top">
                    <span
                      className="inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.06em] uppercase"
                      style={{
                        color: tier.color,
                        backgroundColor: tier.bg,
                        borderColor: tier.border,
                      }}
                    >
                      {rec.risk_category}
                    </span>
                  </td>

                  <td className="py-3 pr-4 align-top font-[var(--font-mono-label)] text-[11px] text-[#56554E]">
                    <div className="text-[#191A17]">
                      {rec.model_name} v{rec.model_version}
                    </div>
                    <div className="mt-0.5 text-[10px] text-[#77766F] uppercase">
                      {rec.analysis_source === 'unknown'
                        ? 'legacy'
                        : rec.analysis_source || 'legacy'}
                    </div>
                  </td>

                  <td
                    className="py-3 pr-5 text-right align-top"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <div className="inline-flex flex-wrap justify-end gap-1.5 font-[var(--font-mono-label)] text-[10.5px] uppercase">
                      {repoAvailable && (
                        <Link
                          to={`/app/commits?commit=${rec.commit_sha}`}
                          onClick={() => onActivateRepository(rec.repository_id)}
                          className="inline-flex items-center gap-1 border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-1 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
                        >
                          <GitCommit className="h-3 w-3" />
                          <span>Commit</span>
                        </Link>
                      )}
                      {repoAvailable && rec.explanation_available && (
                        <Link
                          to={`/app/model-insights?commit=${rec.commit_sha}`}
                          onClick={() => onActivateRepository(rec.repository_id)}
                          className="inline-flex items-center gap-1 border border-[#C65E3D]/45 bg-[#C65E3D]/10 px-2 py-1 text-[#C65E3D] hover:border-[#C65E3D]"
                        >
                          <Sparkles className="h-3 w-3" />
                          <span>SHAP</span>
                        </Link>
                      )}
                      <button
                        type="button"
                        onClick={() => onSelectRecord(rec)}
                        aria-expanded={isSelected}
                        className={`inline-flex cursor-pointer items-center gap-1 border px-2 py-1 uppercase ${
                          isSelected
                            ? 'border-[#191A17] bg-[#191A17] text-[#F3F1E8]'
                            : 'border-[#D8D4C8] bg-[#EAE7DC]/60 text-[#191A17] hover:border-[#C65E3D]'
                        }`}
                      >
                        <Eye className="h-3 w-3" />
                        <span>Details</span>
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile Compact Cards */}
      <div className="divide-y divide-[#D8D4C8] md:hidden">
        {records.map((rec) => {
          const tier = TIER_BADGE_STYLES[rec.risk_category];
          const pct = Math.max(0, Math.min(100, rec.risk_probability * 100));
          const repeatCount = commitCounts.get(rec.commit_sha.toLowerCase()) ?? 1;
          const repoMeta = repoById.get(rec.repository_id);
          const repoAvailable =
            Boolean(repoMeta) && (repoMeta?.indexing_status ?? 'ready') === 'ready';
          const isSelected = selectedAnalysisId === rec.analysis_id;
          const repoDisplay =
            rec.repository_name || repoMeta?.full_name || rec.repository_id;

          return (
            <article
              key={rec.analysis_id}
              className={`space-y-2.5 p-4 ${
                isSelected ? 'bg-[#EAE7DC]/80' : 'bg-[#F3F1E8]'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#191A17]">
                    {repoDisplay}
                  </p>
                  <p className="font-[var(--font-mono-code)] text-[10.5px] text-[#77766F]">
                    {formatUtcTimestamp(rec.analyzed_at_utc)}
                  </p>
                </div>
                <span
                  className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase"
                  style={{
                    color: tier.color,
                    backgroundColor: tier.bg,
                    borderColor: tier.border,
                  }}
                >
                  {rec.risk_category} · {pct.toFixed(1)}%
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <span className="font-[var(--font-mono-code)] text-[12px] text-[#C65E3D]">
                  {rec.short_sha}
                </span>
                <button
                  type="button"
                  onClick={() => void handleCopySha(rec.analysis_id, rec.commit_sha)}
                  className="inline-flex cursor-pointer items-center gap-1 border border-[#D8D4C8] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]"
                >
                  {copiedId === rec.analysis_id ? 'Copied' : 'Copy SHA'}
                </button>
                {repeatCount > 1 && (
                  <span className="border border-[#D8D4C8] bg-[#EAE7DC] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#56554E]">
                    {repeatCount}x on commit
                  </span>
                )}
              </div>

              <p className="text-[13px] text-[#191A17]">
                {rec.message_headline || '(no commit message)'}
              </p>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 font-[var(--font-mono-label)] text-[10px] uppercase">
                <span className="text-[#77766F]">
                  {rec.model_name} v{rec.model_version}
                </span>
                <div className="flex gap-1.5">
                  {repoAvailable && (
                    <Link
                      to={`/app/commits?commit=${rec.commit_sha}`}
                      onClick={() => onActivateRepository(rec.repository_id)}
                      className="border border-[#D8D4C8] px-2 py-1 text-[#191A17]"
                    >
                      Commit
                    </Link>
                  )}
                  {repoAvailable && rec.explanation_available && (
                    <Link
                      to={`/app/model-insights?commit=${rec.commit_sha}`}
                      onClick={() => onActivateRepository(rec.repository_id)}
                      className="border border-[#C65E3D]/45 px-2 py-1 text-[#C65E3D]"
                    >
                      SHAP
                    </Link>
                  )}
                  <button
                    type="button"
                    onClick={() => onSelectRecord(rec)}
                    className="cursor-pointer border border-[#191A17] bg-[#191A17] px-2 py-1 text-[#F3F1E8]"
                  >
                    Details
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
