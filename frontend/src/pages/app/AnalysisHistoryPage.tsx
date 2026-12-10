import { History, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { EmptyState } from '../../components/app/EmptyState';
import { ErrorState } from '../../components/app/ErrorState';
import { LoadingState } from '../../components/app/LoadingState';
import { PageHeader } from '../../components/app/PageHeader';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { fetchHistory } from '../../services/predictionService';
import type { HistoryRecordItem } from '../../types/api';

export function AnalysisHistoryPage() {
  const { selectedRepo, setSelectedRepo, backendRepositories } = useWorkspaceContext();
  const [records, setRecords] = useState<HistoryRecordItem[]>([]);
  const [persistenceNote, setPersistenceNote] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHistory(undefined, 100);
      setRecords(res.records);
      setPersistenceNote(res.persistence_note);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  // Intentional async data fetch on mount.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadHistory();
  }, [loadHistory]);

  return (
    <div className="space-y-8">
      <PageHeader
        index="06"
        label="Historical Audit Log"
        title="Analysis History"
        description="Real commit risk predictions persisted by POST /api/v1/predict and POST /api/v1/analyze."
        badge={
          <button
            type="button"
            onClick={() => void loadHistory()}
            disabled={loading}
            className="inline-flex cursor-pointer items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase hover:border-[#C65E3D]"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#C65E3D] ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh Ledger</span>
          </button>
        }
      />

      <BackendStatusNotice
        connected={!error}
        label={error ? 'Backend Unavailable' : 'Persisted Analysis Ledger'}
        detail={
          error
            ? formatApiError(error).message
            : persistenceNote || 'Showing real prediction records stored on backend.'
        }
        rightBadge={`${records.length} Records`}
      />

      {loading ? (
        <LoadingState label="Loading persisted analysis history..." />
      ) : error ? (
        <ErrorState
          title={formatApiError(error).title}
          description={formatApiError(error).message}
          onRetry={() => void loadHistory()}
        />
      ) : records.length === 0 ? (
        <EmptyState
          icon={History}
          eyebrow="Empty Analysis Ledger"
          title="No persisted analyses recorded yet"
          description="Run a live commit risk prediction in Commit Intelligence or Repositories to persist real evaluations here."
          statusLabel="0 Stored Records"
          plannedCapabilities={[
            'Persists commit SHA, predicted probability, threshold tier, model version, and timestamp.',
            'Direct deep-links to local SHAP attributions for each analyzed commit.',
          ]}
        />
      ) : (
        <section className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[13px]">
              <thead>
                <tr className="border-b border-[#D8D4C8] font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                  <th className="py-2.5 pr-4">Analyzed At</th>
                  <th className="py-2.5 pr-4">Repository</th>
                  <th className="py-2.5 pr-4">Commit</th>
                  <th className="py-2.5 pr-4">Message</th>
                  <th className="py-2.5 pr-4">Probability</th>
                  <th className="py-2.5 pr-4">Risk Tier</th>
                  <th className="py-2.5 pr-4">Model</th>
                  <th className="py-2.5">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D4C8]">
                {records.map((rec) => {
                  const color = RISK_TIER_COLORS[rec.risk_category];
                  return (
                    <tr key={rec.analysis_id}>
                      <td className="py-2.5 pr-4 font-[var(--font-mono-code)] text-[11.5px] text-[#77766F]">
                        {rec.analyzed_at_utc.slice(0, 19).replace('T', ' ')}
                      </td>
                      <td className="py-2.5 pr-4 font-[var(--font-mono-label)] text-[11px] uppercase text-[#191A17]">
                        <span>{rec.repository_id}</span>
                        {rec.is_external_repository && (
                          <span className="ml-1.5 border border-[#D99442]/45 bg-[#D99442]/10 px-1 py-0.5 text-[9px] text-[#9A631A]">
                            External
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 pr-4 font-[var(--font-mono-code)] text-[12px] text-[#C65E3D]">
                        {rec.short_sha}
                      </td>
                      <td className="max-w-xs truncate py-2.5 pr-4 text-[#191A17]">
                        {rec.message_headline || '(no message)'}
                      </td>
                      <td className="py-2.5 pr-4 font-[var(--font-mono-code)]">
                        {(rec.risk_probability * 100).toFixed(2)}%
                      </td>
                      <td className="py-2.5 pr-4">
                        <span
                          className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase"
                          style={{ color, borderColor: `${color}66` }}
                        >
                          {rec.risk_category}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                        {rec.model_name} v{rec.model_version}
                      </td>
                      <td className="py-2.5 font-[var(--font-mono-label)] text-[10.5px] uppercase">
                        <div className="flex gap-2">
                          <Link
                            to={`/app/commits?commit=${rec.commit_sha}`}
                            onClick={() => {
                              const target = backendRepositories.find(
                                (r) => r.repository_id === rec.repository_id,
                              );
                              if (target && selectedRepo.id !== target.repository_id) {
                                const parts = target.full_name.split('/');
                                setSelectedRepo({
                                  ...selectedRepo,
                                  id: target.repository_id,
                                  owner: parts.length > 1 ? parts[0] : target.repository_id,
                                  name: parts.length > 1 ? parts[1] : target.full_name,
                                  branch: target.default_branch ?? 'main',
                                });
                              }
                            }}
                            className="text-[#191A17] hover:text-[#C65E3D]"
                          >
                            Commit
                          </Link>
                          <Link
                            to={`/app/model-insights?commit=${rec.commit_sha}`}
                            onClick={() => {
                              const target = backendRepositories.find(
                                (r) => r.repository_id === rec.repository_id,
                              );
                              if (target && selectedRepo.id !== target.repository_id) {
                                const parts = target.full_name.split('/');
                                setSelectedRepo({
                                  ...selectedRepo,
                                  id: target.repository_id,
                                  owner: parts.length > 1 ? parts[0] : target.repository_id,
                                  name: parts.length > 1 ? parts[1] : target.full_name,
                                  branch: target.default_branch ?? 'main',
                                });
                              }
                            }}
                            className="text-[#C65E3D] hover:underline"
                          >
                            SHAP
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
