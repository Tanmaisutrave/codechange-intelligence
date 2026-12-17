import {
  Activity,
  FileCode2,
  GitCommit,
  Info,
  Network,
  ShieldAlert,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import type { FileRiskItem } from '../../types/api';
import {
  deriveEvidenceBasedTestingNotes,
  FILE_RISK_CATEGORY_COLORS,
} from '../../utils/fileRiskHelpers';

interface FileDetailPanelProps {
  file: FileRiskItem | null;
  repositoryId: string;
}

function formatMetricNumber(val: number | null | undefined, suffix = ''): string {
  if (val === null || val === undefined) return 'Unavailable';
  return `${val.toLocaleString()}${suffix}`;
}

export function FileDetailPanel({ file, repositoryId }: FileDetailPanelProps) {
  if (!file) {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 text-center font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
        Select a file row to inspect contributing factors, complexity, coupling, and history.
      </div>
    );
  }

  const colorMeta = FILE_RISK_CATEGORY_COLORS[file.risk_category];
  const m = file.metrics;
  const testingNotes = deriveEvidenceBasedTestingNotes(file);
  const formattedDate = m.last_modified_utc
    ? m.last_modified_utc.slice(0, 10)
    : 'Unavailable';

  return (
    <aside
      aria-label="File risk details"
      className="space-y-5 border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6"
    >
      {/* Header */}
      <div className="border-b border-[#31322C] pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
            File Risk Dossier
          </span>
          <span
            className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
            style={{
              color: colorMeta.dark,
              borderColor: `${colorMeta.dark}66`,
              backgroundColor: `${colorMeta.dark}14`,
            }}
          >
            {file.risk_category} · {file.risk_classification}
          </span>
        </div>

        <div className="mt-2.5 flex items-start gap-2">
          <FileCode2
            className="mt-0.5 h-4 w-4 shrink-0"
            style={{ color: colorMeta.dark }}
          />
          <p className="break-all font-[var(--font-mono-code)] text-[13.5px] font-medium text-[#F3F1E8]">
            {file.file_path}
          </p>
        </div>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <p className="font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
            {repositoryId} · {file.language} · Updated {formattedDate}
          </p>
          <Link
            to={`/app/dependencies?file=${encodeURIComponent(file.file_path)}`}
            className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:underline"
          >
            <Network className="h-3 w-3" />
            <span>Dependency Graph</span>
          </Link>
        </div>
      </div>

      {/* Risk Score & Signal Coverage */}
      <div className="grid grid-cols-2 gap-3 border-b border-[#31322C] pb-4">
        <div className="border border-[#31322C] bg-[#232420] p-3">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            Heuristic Risk Indicator
          </span>
          {file.risk_score !== null ? (
            <div className="mt-1 flex items-baseline gap-1">
              <span
                className="font-[var(--font-serif)] text-4xl leading-none"
                style={{ color: colorMeta.dark }}
              >
                {file.risk_score.toFixed(1)}
              </span>
              <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                /100
              </span>
            </div>
          ) : (
            <p className="mt-2 font-[var(--font-mono-label)] text-[12px] text-[#A8A69E]">
              Unavailable
            </p>
          )}
        </div>

        <div className="border border-[#31322C] bg-[#232420] p-3">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            Signal Coverage
          </span>
          <p className="mt-1 font-[var(--font-serif)] text-3xl leading-none text-[#F3F1E8]">
            {Math.round(file.signal_coverage_ratio * 100)}%
          </p>
          <span className="mt-1 block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E]">
            {file.available_signals.length} active / {file.missing_signals.length} missing
          </span>
        </div>
      </div>

      {/* Scope / Limitation Notice */}
      {file.limitation_note && (
        <div className="flex items-start gap-2 border border-[#31322C] bg-[#161714] p-3 text-[12px] leading-relaxed text-[#D8D4C8]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D99442]" />
          <p>{file.limitation_note}</p>
        </div>
      )}

      {/* Contributing Factors */}
      <div>
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          Contributing Risk Factors
        </span>
        {file.supporting_factors.length === 0 ? (
          <p className="mt-2 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
            No contributing risk factors available for this file.
          </p>
        ) : (
          <div className="mt-3 space-y-2.5">
            {file.supporting_factors.map((factor) => {
              const barWidth = Math.min(100, Math.max(2, factor.normalized_score * 100));
              return (
                <div key={factor.factor_key}>
                  <div className="flex items-center justify-between font-[var(--font-mono-label)] text-[10.5px]">
                    <span className="text-[#F3F1E8]">{factor.label}</span>
                    <span className="text-[#E58A6A]">
                      +{factor.weighted_contribution.toFixed(1)} pts (
                      {Math.round(factor.weight * 100)}%)
                    </span>
                  </div>
                  <div className="mt-1 h-1.5 w-full bg-[#2B2C27]">
                    <div
                      className="h-full bg-[#C65E3D]"
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                  <p className="mt-1 font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E]">
                    {factor.evidence}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Structural Complexity & Churn Metrics */}
      <div className="border-t border-[#31322C] pt-4">
        <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          <Activity className="h-3.5 w-3.5 text-[#C65E3D]" />
          <span>Complexity & Churn Metrics</span>
        </span>
        <dl className="mt-2.5 grid grid-cols-2 gap-2 font-[var(--font-mono-code)] text-[11px]">
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Cyclomatic Complexity</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.cyclomatic_complexity)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Max Nesting Depth</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.max_nesting_depth)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Source LOC / Functions</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.loc)} / {formatMetricNumber(m.function_count)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Total Churn (+/−)</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.total_churn)} (
              {m.lines_added_total !== null ? `+${m.lines_added_total}` : '—'}/
              {m.lines_deleted_total !== null ? `-${m.lines_deleted_total}` : '—'})
            </dd>
          </div>
        </dl>
      </div>

      {/* Historical Change & Dependency Coupling */}
      <div className="border-t border-[#31322C] pt-4">
        <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
          <GitCommit className="h-3.5 w-3.5 text-[#72947B]" />
          <span>History & Coupling</span>
        </span>
        <dl className="mt-2.5 grid grid-cols-2 gap-2 font-[var(--font-mono-code)] text-[11px]">
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Commits (30d)</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.commit_count)} ({formatMetricNumber(m.recent_commits_30d)})
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Contributors</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.distinct_authors_count)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Incoming / Outgoing</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {formatMetricNumber(m.incoming_dependencies)} /{' '}
              {formatMetricNumber(m.outgoing_dependencies)}
            </dd>
          </div>
          <div className="border border-[#31322C] bg-[#161714] px-2.5 py-2">
            <dt className="text-[9.5px] text-[#A8A69E] uppercase">Circular Cycle</dt>
            <dd className="mt-0.5 text-[#F3F1E8]">
              {m.in_circular_dependency ? 'Yes' : 'No'}
            </dd>
          </div>
        </dl>

        <div className="mt-3 flex justify-end">
          <Link
            to="/app/commits"
            className="font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:underline"
          >
            Inspect Commit-Level ML Predictions →
          </Link>
        </div>
      </div>

      {/* Evidence-Based Testing Recommendations (shown ONLY when supported by actual metrics) */}
      {testingNotes.length > 0 && (
        <div className="border-t border-[#31322C] pt-4">
          <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D99442] uppercase">
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>Evidence-Based Testing Focus</span>
          </span>
          <ul className="mt-2 space-y-1.5 text-[12.5px] text-[#D8D4C8]">
            {testingNotes.map((note) => (
              <li key={note} className="flex items-start gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </aside>
  );
}
