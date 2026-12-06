import { FolderGit2, GitBranch } from 'lucide-react';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import type { RepositoryRecord } from '../../data/repositoryData';

interface RepositoryListPanelProps {
  repositories: RepositoryRecord[];
  selectedRepoId: string;
  onSelectRepo: (repoId: string) => void;
}

const HEALTH_STYLE: Record<RepositoryRecord['healthLabel'], string> = {
  'Needs Attention': 'text-[#D95749]',
  Moderate: 'text-[#D99442]',
  Healthy: 'text-[#72947B]',
};

export function RepositoryListPanel({
  repositories,
  selectedRepoId,
  onSelectRepo,
}: RepositoryListPanelProps) {
  return (
    <section aria-label="Repositories" className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
          Tracked Repositories ({repositories.length})
        </span>
        <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
          Select to inspect
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {repositories.map((repo) => {
          const isSelected = repo.id === selectedRepoId;
          const tierColor = RISK_TIER_COLORS[repo.riskStatus];

          return (
            <button
              key={repo.id}
              type="button"
              onClick={() => onSelectRepo(repo.id)}
              aria-pressed={isSelected}
              className={`flex w-full cursor-pointer flex-col justify-between border p-5 text-left transition-colors duration-150 ${
                isSelected
                  ? 'border-[#C65E3D] bg-[#1B1C19] text-[#F3F1E8]'
                  : 'border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17] hover:border-[#77766F]'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2 border-b pb-3.5 border-current/15">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <FolderGit2 className="h-4 w-4 shrink-0 text-[#C65E3D]" />
                      <span className="truncate font-[var(--font-mono-code)] text-[14px] font-medium">
                        {repo.name}
                      </span>
                    </div>
                    <p
                      className={`mt-1 font-[var(--font-mono-label)] text-[10.5px] ${
                        isSelected ? 'text-[#A8A69E]' : 'text-[#77766F]'
                      }`}
                    >
                      {repo.owner} · {repo.language}
                    </p>
                  </div>

                  <span
                    className="shrink-0 border px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase"
                    style={{
                      color: tierColor,
                      borderColor: `${tierColor}66`,
                      backgroundColor: `${tierColor}18`,
                    }}
                  >
                    {repo.riskStatus}
                  </span>
                </div>

                <div className="mt-4 flex items-baseline justify-between gap-2">
                  <div>
                    <span
                      className={`block font-[var(--font-mono-label)] text-[9.5px] uppercase ${
                        isSelected ? 'text-[#A8A69E]' : 'text-[#77766F]'
                      }`}
                    >
                      Overall Risk
                    </span>
                    <span
                      className="font-[var(--font-serif)] text-3xl leading-none"
                      style={{ color: tierColor }}
                    >
                      {repo.overallRiskScore}
                      <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                        /100
                      </span>
                    </span>
                  </div>

                  <div className="text-right font-[var(--font-mono-label)] text-[10.5px]">
                    <span className={`block font-medium ${HEALTH_STYLE[repo.healthLabel]}`}>
                      {repo.healthLabel}
                    </span>
                    <span className={isSelected ? 'text-[#A8A69E]' : 'text-[#77766F]'}>
                      {repo.lastScanDate}
                    </span>
                  </div>
                </div>
              </div>

              <div
                className={`mt-4 flex flex-wrap items-center justify-between gap-2 border-t pt-3 font-[var(--font-mono-label)] text-[10.5px] ${
                  isSelected
                    ? 'border-[#31322C] text-[#D8D4C8]'
                    : 'border-[#D8D4C8] text-[#77766F]'
                }`}
              >
                <span className="inline-flex items-center gap-1">
                  <GitBranch className="h-3 w-3 text-[#C65E3D]" />
                  {repo.defaultBranch}
                </span>
                <span>
                  {repo.fileCount} files · {repo.commitsAnalyzed} commits
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
