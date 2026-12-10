import { FileCode2, Info, Search } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { analyzeCommit } from '../../services/predictionService';
import { fetchRepositoryCommits } from '../../services/repositoryService';
import type { AnalyzeResponse, CommitSummaryItem } from '../../types/api';

export function FileRiskExplorerPage() {
  const { selectedRepo } = useWorkspaceContext();
  const [searchParams] = useSearchParams();
  const commitParam = searchParams.get('commit');

  const [recentCommits, setRecentCommits] = useState<CommitSummaryItem[]>([]);
  const [shaInput, setShaInput] = useState(commitParam ?? '');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);

  const inspectCommitFiles = useCallback(
    async (sha?: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await analyzeCommit(selectedRepo.id, sha);
        setAnalysis(res);
        setShaInput(res.analyzed_commit.commit_sha);
      } catch (err) {
        setError(err);
      } finally {
        setLoading(false);
      }
    },
    [selectedRepo.id],
  );

  // State resets on repo/commitParam change before async fetch — intentional.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    setAnalysis(null);
    setError(null);
    void fetchRepositoryCommits(selectedRepo.id, { limit: 12 })
      .then((res) => setRecentCommits(res.commits))
      .catch(() => {
        setRecentCommits([]);
      });
    void inspectCommitFiles(commitParam ?? undefined);
  }, [commitParam, inspectCommitFiles, selectedRepo.id]);

  return (
    <div className="space-y-8">
      <PageHeader
        index="03"
        label="File-Level Context"
        title="File Risk Explorer"
        description="Inspect changed files contributing to commit-level defect predictions."
        badge={
          <span className="border border-[#D99442]/45 bg-[#D99442]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#9A631A] uppercase">
            Commit-Level Model Scope
          </span>
        }
      />

      <div
        role="note"
        className="flex items-start gap-3 border border-[#D99442]/45 bg-[#D99442]/10 px-4 py-3 text-[13px] text-[#191A17]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
        <p>
          <strong>Honest Modeling Scope:</strong>{' '}
          {analysis?.file_risk_limitation ??
            'The trained ML pipeline predicts defect risk at the commit level rather than generating independent per-file ML defect probabilities. Below are real changed files and churn metrics for the inspected commit.'}
        </p>
      </div>

      <BackendStatusNotice
        connected={!error}
        label={error ? 'Backend Error' : 'Connected to FastAPI Analyzer'}
        detail={
          error
            ? formatApiError(error).message
            : `Inspecting changed files from ${selectedRepo.id}`
        }
      />

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void inspectCommitFiles(shaInput.trim() || undefined);
        }}
        className="flex flex-col gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 sm:flex-row sm:items-center"
      >
        <select
          value={shaInput}
          onChange={(e) => {
            setShaInput(e.target.value);
            void inspectCommitFiles(e.target.value);
          }}
          aria-label="Select recent indexed commit"
          className="flex-1 border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17]"
        >
          {recentCommits.map((c) => (
            <option key={c.commit_sha} value={c.commit_sha}>
              {c.short_sha} · {c.files_changed} files · {c.message_headline}
            </option>
          ))}
        </select>
        <div className="flex gap-2">
          <input
            type="text"
            value={shaInput}
            onChange={(e) => setShaInput(e.target.value)}
            placeholder="Or enter commit SHA..."
            aria-label="Commit SHA input"
            className="w-64 border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17]"
          />
          <EditorialButton type="submit" variant="primary" disabled={loading}>
            <Search className="h-3.5 w-3.5" />
            <span>Inspect Files</span>
          </EditorialButton>
        </div>
      </form>

      {loading ? (
        <LoadingState label="Loading changed files & commit prediction..." />
      ) : error ? (
        <ErrorState
          title={formatApiError(error).title}
          description={formatApiError(error).message}
          onRetry={() => void inspectCommitFiles(shaInput.trim() || undefined)}
        />
      ) : !analysis || analysis.changed_files.length === 0 ? (
        <EmptyState
          icon={FileCode2}
          eyebrow="No Changed Files"
          title="Selected commit modified zero files"
          description="Some empty or merge commits contain zero diff entries in Git."
          statusLabel="0 Files"
          plannedCapabilities={['Select another commit above to inspect changed paths.']}
        />
      ) : (
        <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D8D4C8] pb-4">
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                Commit {analysis.analyzed_commit.short_sha} · Commit Risk{' '}
                {(analysis.prediction.risk_probability * 100).toFixed(1)}% (
                {analysis.prediction.risk_category})
              </span>
              <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                Changed Files ({analysis.changed_files.length})
              </h2>
            </div>
            <Link
              to={`/app/model-insights?commit=${analysis.analyzed_commit.commit_sha}`}
              className="border border-[#D8D4C8] px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase hover:border-[#C65E3D] hover:text-[#C65E3D]"
            >
              Inspect SHAP Attribution →
            </Link>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-[13px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                  <th className="py-2.5 pr-4">File Path</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Additions</th>
                  <th className="py-2.5 pr-4">Deletions</th>
                  <th className="py-2.5 pr-4">Binary</th>
                  <th className="py-2.5">Attribution Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {analysis.changed_files.map((cf) => (
                  <tr key={`${cf.path}-${cf.status}`}>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)] text-[12px] text-[#191A17]">
                      {cf.path}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-label)] text-[11px] uppercase text-[#77766F]">
                      {cf.status}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)] text-[#4B6B54]">
                      +{cf.additions}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-code)] text-[#D95749]">
                      −{cf.deletions}
                    </td>
                    <td className="py-2.5 pr-4 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                      {cf.is_binary ? 'Yes' : 'No'}
                    </td>
                    <td className="py-2.5 text-[12px] text-[#77766F]">{cf.scope_note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
