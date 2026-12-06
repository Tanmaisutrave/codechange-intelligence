import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  CheckCircle2,
  GitBranch,
  GitCommit,
  Play,
  RefreshCw,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import type { RepositoryRecord } from '../../data/repositoryData';

interface RepositoryDetailPanelProps {
  repository: RepositoryRecord;
  selectedBranch: string;
  onSelectBranch: (branch: string) => void;
  onSimulateScan: () => void;
  scanPhase: 'idle' | 'scanning' | 'complete';
  scanProgressLabel: string;
}

export function RepositoryDetailPanel({
  repository,
  selectedBranch,
  onSelectBranch,
  onSimulateScan,
  scanPhase,
  scanProgressLabel,
}: RepositoryDetailPanelProps) {
  const prefersReducedMotion = useReducedMotion();
  const tierColor = RISK_TIER_COLORS[repository.riskStatus];
  const dist = repository.riskDistribution;
  const distTotal = dist.critical + dist.high + dist.medium + dist.low || 1;

  return (
    <section
      aria-label="Selected repository overview"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      {/* Top Bar */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 p-5 sm:flex-row sm:items-center sm:p-6">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
              Repository Inspector
            </span>
            {repository.isUserAddedDemo && (
              <span className="border border-[#D8D4C8] bg-[#F3F1E8] px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F] uppercase">
                Added Demo Repo
              </span>
            )}
          </div>
          <h2 className="mt-1 font-[var(--font-mono-code)] text-xl font-medium text-[#191A17]">
            {repository.owner} / {repository.name}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
            <span>Branch:</span>
            <select
              value={selectedBranch}
              onChange={(e) => onSelectBranch(e.target.value)}
              aria-label="Select repository branch"
              className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1.5 font-[var(--font-mono-code)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
            >
              {repository.branches.map((branch) => (
                <option key={branch} value={branch}>
                  {branch}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            onClick={onSimulateScan}
            disabled={scanPhase === 'scanning'}
            className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 text-[13px] font-medium text-[#F3F1E8] transition-colors hover:border-[#A94C31] hover:bg-[#A94C31] disabled:cursor-wait disabled:opacity-70"
          >
            {scanPhase === 'scanning' ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5 fill-current" />
            )}
            <span>
              {scanPhase === 'scanning' ? 'Simulating Scan...' : 'Analyze Repository'}
            </span>
          </button>
        </div>
      </div>

      {/* Simulated Scan Feedback Banner */}
      <AnimatePresence>
        {scanPhase !== 'idle' && (
          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
            className="overflow-hidden border-b border-[#D8D4C8] bg-[#1B1C19] text-[#F3F1E8]"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 sm:px-6">
              <div className="flex items-center gap-2.5">
                {scanPhase === 'complete' ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#72947B]" />
                ) : (
                  <RefreshCw className="h-4 w-4 shrink-0 animate-spin text-[#C65E3D]" />
                )}
                <span className="font-[var(--font-mono-label)] text-[11.5px]">
                  {scanProgressLabel}
                </span>
              </div>
              <span className="border border-[#31322C] bg-[#232420] px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#D99442] uppercase">
                Frontend Demo Simulation
              </span>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Details Grid */}
      <div className="grid grid-cols-1 divide-y divide-[#D8D4C8] lg:grid-cols-12 lg:divide-x lg:divide-y-0">
        {/* Left: Latest Commit + Risk Distribution */}
        <div className="space-y-6 p-5 sm:p-6 lg:col-span-7">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              Latest Indexed Commit
            </span>
            <div className="mt-2.5 border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 font-[var(--font-mono-code)] text-[12.5px] font-medium text-[#C65E3D]">
                  <GitCommit className="h-3.5 w-3.5" />
                  {repository.latestCommit.hash}
                </span>
                <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                  {repository.latestCommit.author} · {repository.latestCommit.timestamp}
                </span>
              </div>
              <p className="mt-2 text-[14px] font-medium text-[#191A17]">
                {repository.latestCommit.message}
              </p>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#D8D4C8] pt-2.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                <span className="inline-flex items-center gap-1">
                  <GitBranch className="h-3 w-3 text-[#C65E3D]" />
                  {selectedBranch}
                </span>
                <Link
                  to={`/app/commits?commit=${repository.latestCommit.hash}`}
                  className="inline-flex items-center gap-1 text-[#C65E3D] hover:text-[#A94C31]"
                >
                  <span>Inspect in Commit Intelligence</span>
                  <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                Repository Risk Distribution
              </span>
              <span
                className="font-[var(--font-mono-label)] text-[11px] font-medium"
                style={{ color: tierColor }}
              >
                Score {repository.overallRiskScore}/100 · {repository.riskStatus}
              </span>
            </div>

            <div className="mt-2.5 flex h-3 w-full overflow-hidden border border-[#D8D4C8] bg-[#EAE7DC]">
              <div
                style={{
                  width: `${(dist.critical / distTotal) * 100}%`,
                  backgroundColor: RISK_TIER_COLORS.Critical,
                }}
                title={`Critical: ${dist.critical}`}
              />
              <div
                style={{
                  width: `${(dist.high / distTotal) * 100}%`,
                  backgroundColor: RISK_TIER_COLORS.High,
                }}
                title={`High: ${dist.high}`}
              />
              <div
                style={{
                  width: `${(dist.medium / distTotal) * 100}%`,
                  backgroundColor: RISK_TIER_COLORS.Medium,
                }}
                title={`Medium: ${dist.medium}`}
              />
              <div
                style={{
                  width: `${(dist.low / distTotal) * 100}%`,
                  backgroundColor: RISK_TIER_COLORS.Low,
                }}
                title={`Low: ${dist.low}`}
              />
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2 font-[var(--font-mono-label)] text-[10.5px] sm:grid-cols-4">
              <span className="text-[#D95749]">Critical: {dist.critical}</span>
              <span className="text-[#C65E3D]">High: {dist.high}</span>
              <span className="text-[#D99442]">Medium: {dist.medium}</span>
              <span className="text-[#72947B]">Low: {dist.low}</span>
            </div>
          </div>
        </div>

        {/* Right: High-Risk Files & Previous Scan Info */}
        <div className="space-y-6 p-5 sm:p-6 lg:col-span-5">
          <div>
            <div className="flex items-center justify-between">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                Flagged Files ({repository.fileCount} analyzed)
              </span>
              <Link
                to="/app/files"
                className="font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:text-[#A94C31]"
              >
                Explore all →
              </Link>
            </div>

            <div className="mt-2.5 space-y-2">
              {repository.highRiskFiles.map((file) => {
                const fColor = RISK_TIER_COLORS[file.riskTier];
                return (
                  <Link
                    key={file.path}
                    to={`/app/files?file=${encodeURIComponent(file.path)}`}
                    className="flex items-center justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/35 px-3 py-2 transition-colors hover:border-[#C65E3D]"
                  >
                    <span className="truncate font-[var(--font-mono-code)] text-[11.5px] text-[#191A17]">
                      {file.path}
                    </span>
                    <span
                      className="shrink-0 font-[var(--font-mono-label)] text-[11px] font-medium"
                      style={{ color: fColor }}
                    >
                      {file.riskScore}
                    </span>
                  </Link>
                );
              })}
            </div>
          </div>

          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              Previous Scans
            </span>
            <div className="mt-2.5 divide-y divide-[#D8D4C8] border border-[#D8D4C8]">
              {repository.previousScans.map((scan) => (
                <div
                  key={scan.id}
                  className="flex items-center justify-between gap-2 px-3 py-2.5 font-[var(--font-mono-label)] text-[11px]"
                >
                  <div>
                    <p className="text-[#191A17]">{scan.date}</p>
                    <p className="text-[10px] text-[#77766F]">
                      {scan.branch} · {scan.filesAnalyzed} files
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="block font-medium text-[#191A17]">
                      Score {scan.riskScore}
                    </span>
                    <span className="text-[9.5px] text-[#72947B]">
                      {scan.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
