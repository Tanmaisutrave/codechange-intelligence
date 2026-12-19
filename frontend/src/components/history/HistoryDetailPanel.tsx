import {
  Check,
  Copy,
  Filter,
  GitCommit,
  Info,
  Sparkles,
  X,
} from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { HistoryRecordItem, RepositorySummaryItem } from '../../types/api';

interface HistoryDetailPanelProps {
  record: HistoryRecordItem | null;
  repositories: RepositorySummaryItem[];
  sameCommitCount: number;
  onFilterByCommit: (commitSha: string) => void;
  onActivateRepository: (repositoryId: string) => void;
  onClose: () => void;
}

export function HistoryDetailPanel({
  record,
  repositories,
  sameCommitCount,
  onFilterByCommit,
  onActivateRepository,
  onClose,
}: HistoryDetailPanelProps) {
  const [copiedSha, setCopiedSha] = useState(false);

  if (!record) {
    return null;
  }

  const repoMeta = repositories.find((r) => r.repository_id === record.repository_id);
  const repoAvailable =
    Boolean(repoMeta) && (repoMeta?.indexing_status ?? 'ready') === 'ready';
  const repoDisplay =
    record.repository_name || repoMeta?.full_name || record.repository_id;
  const pct = (record.risk_probability * 100).toFixed(2);

  const handleCopySha = async () => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(record.commit_sha);
      }
      setCopiedSha(true);
      window.setTimeout(() => setCopiedSha(false), 1500);
    } catch {
      setCopiedSha(false);
    }
  };

  return (
    <aside
      aria-label="Analysis record details"
      className="space-y-4 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="flex items-start justify-between gap-3 border-b border-[#D8D4C8] pb-4">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Analysis Event Inspector
          </span>
          <h2 className="mt-1 font-[var(--font-mono-code)] text-base font-semibold text-[#191A17]">
            {record.analysis_id}
          </h2>
          <p className="mt-1 text-[13px] text-[#56554E]">
            This record represents the risk assessment generated when this commit was analyzed.
          </p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close analysis details"
          className="cursor-pointer border border-[#D8D4C8] bg-[#EAE7DC]/70 p-1.5 text-[#56554E] hover:border-[#C65E3D] hover:text-[#191A17]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Explicit Context Distinction */}
      <div className="grid grid-cols-1 gap-2.5 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-3.5 text-[12px] text-[#191A17] sm:grid-cols-3">
        <div>
          <span className="font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#77766F] uppercase">
            Historical Analysis Record
          </span>
          <p className="mt-1 text-[#56554E]">
            Point-in-time prediction snapshot captured at{' '}
            <span className="font-[var(--font-mono-code)] text-[#191A17]">
              {record.analyzed_at_utc}
            </span>
            .
          </p>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#77766F] uppercase">
            Current Repository State
          </span>
          <p className="mt-1 text-[#56554E]">
            {repoAvailable
              ? `Indexed & ready (${repoMeta?.commits_count ?? '—'} commits on workspace).`
              : 'Repository is currently unavailable or not indexed in workspace.'}
          </p>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#77766F] uppercase">
            Actual Bug Outcome
          </span>
          <p className="mt-1 text-[#56554E]">
            Not recorded here. Predicted probability indicates estimated risk likelihood, not proof of a bug.
          </p>
        </div>
      </div>

      {/* Core Fields */}
      <dl className="grid grid-cols-1 gap-3 text-[13px] sm:grid-cols-2">
        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Repository
          </dt>
          <dd className="mt-1 font-[var(--font-mono-label)] text-[12px] text-[#191A17]">
            {repoDisplay}{' '}
            <span className="text-[#77766F]">
              ({record.is_external_repository ? 'External' : 'Baseline'})
            </span>
          </dd>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Commit SHA
          </dt>
          <dd className="mt-1 flex items-center justify-between gap-2 font-[var(--font-mono-code)] text-[11.5px] break-all text-[#C65E3D]">
            <span>{record.commit_sha}</span>
            <button
              type="button"
              onClick={() => void handleCopySha()}
              aria-label="Copy full commit SHA from details"
              className="inline-flex shrink-0 cursor-pointer items-center gap-1 border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#191A17] hover:border-[#C65E3D]"
            >
              {copiedSha ? (
                <>
                  <Check className="h-3 w-3 text-[#2F6240]" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="h-3 w-3" />
                  <span>Copy</span>
                </>
              )}
            </button>
          </dd>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Prediction Probability & Tier
          </dt>
          <dd className="mt-1 text-[#191A17]">
            <span className="font-[var(--font-mono-code)] font-semibold">{pct}%</span> ·{' '}
            <span className="font-[var(--font-mono-label)] uppercase">
              {record.risk_category}
            </span>
            <p className="mt-0.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              {record.probability_calibrated ? 'Calibrated' : 'Uncalibrated score'} ·
              Threshold {record.threshold_used.toFixed(2)} · Class{' '}
              {record.predicted_class === 1 ? 'Elevated (1)' : 'Below Threshold (0)'}
            </p>
          </dd>
        </div>

        <div className="border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3">
          <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
            Model & Provenance
          </dt>
          <dd className="mt-1 text-[#191A17]">
            <div className="font-[var(--font-mono-label)] text-[12px]">
              {record.model_name} v{record.model_version}
            </div>
            <p className="mt-0.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
              Source:{' '}
              {record.analysis_source === 'analyze'
                ? 'POST /api/v1/analyze'
                : record.analysis_source === 'predict'
                  ? 'POST /api/v1/predict'
                  : 'Legacy / Unspecified'}{' '}
              · Status: {record.prediction_status ?? 'succeeded'}
            </p>
          </dd>
        </div>
      </dl>

      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3.5">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
          Full Commit Message
        </span>
        <p className="mt-1.5 text-[13.5px] leading-relaxed text-[#191A17]">
          {record.message_headline || '(no commit message recorded)'}
        </p>
        <p className="mt-1 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
          Author: {record.author_name || 'Unknown'} · Commit Date:{' '}
          {record.commit_timestamp_utc || 'Unknown'}
        </p>
      </div>

      {sameCommitCount > 1 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border border-[#C65E3D]/35 bg-[#C65E3D]/8 px-3.5 py-2.5 text-[12px]">
          <span className="inline-flex items-center gap-2 text-[#191A17]">
            <Info className="h-3.5 w-3.5 text-[#C65E3D]" />
            <span>
              {sameCommitCount} separate analysis runs share this commit SHA in the current slice.
            </span>
          </span>
          <button
            type="button"
            onClick={() => onFilterByCommit(record.commit_sha)}
            className="inline-flex cursor-pointer items-center gap-1 border border-[#C65E3D]/60 bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:bg-[#C65E3D]/10"
          >
            <Filter className="h-3 w-3" />
            <span>Filter All Runs For Commit</span>
          </button>
        </div>
      )}

      {/* Action Buttons (only rendered when actually supported) */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#D8D4C8] pt-3">
        <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
          Domain status: {record.model_domain_status ?? 'in_domain_baseline'}
        </span>

        <div className="flex flex-wrap gap-2 font-[var(--font-mono-label)] text-[10.5px] uppercase">
          {repoAvailable ? (
            <Link
              to={`/app/commits?commit=${record.commit_sha}`}
              onClick={() => onActivateRepository(record.repository_id)}
              className="inline-flex items-center gap-1.5 border border-[#D8D4C8] bg-[#EAE7DC]/60 px-3 py-1.5 text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
            >
              <GitCommit className="h-3.5 w-3.5" />
              <span>View Commit</span>
            </Link>
          ) : (
            <span className="border border-[#D8D4C8] px-3 py-1.5 text-[#77766F]">
              Commit view unavailable (repository not indexed)
            </span>
          )}

          {repoAvailable && record.explanation_available && (
            <Link
              to={`/app/model-insights?commit=${record.commit_sha}`}
              onClick={() => onActivateRepository(record.repository_id)}
              className="inline-flex items-center gap-1.5 border border-[#C65E3D] bg-[#C65E3D] px-3 py-1.5 text-[#F3F1E8] hover:opacity-90"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>View SHAP Explanation</span>
            </Link>
          )}
        </div>
      </div>
    </aside>
  );
}
