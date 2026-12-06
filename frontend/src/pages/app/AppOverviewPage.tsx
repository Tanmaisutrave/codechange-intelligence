import {
  ArrowRight,
  FileSearch,
  FolderGit2,
  GitBranch,
  GitCommit,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageHeader } from '../../components/app/PageHeader';
import { OVERVIEW_QUICK_ACTIONS } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

const ACTION_ICONS = [FolderGit2, GitCommit, FileSearch, Sparkles];

const TIER_STYLES = {
  High: {
    text: '#D95749',
    border: 'rgba(217, 87, 73, 0.45)',
    bg: 'rgba(217, 87, 73, 0.1)',
  },
  Medium: {
    text: '#D99442',
    border: 'rgba(217, 148, 66, 0.45)',
    bg: 'rgba(217, 148, 66, 0.1)',
  },
  Low: {
    text: '#72947B',
    border: 'rgba(114, 148, 123, 0.45)',
    bg: 'rgba(114, 148, 123, 0.1)',
  },
};

export function AppOverviewPage() {
  const { selectedRepo } = useWorkspaceContext();
  const repoTierStyle = TIER_STYLES[selectedRepo.illustrativeRisk];

  return (
    <div className="space-y-8">
      <PageHeader
        index="00"
        label="Workspace Overview"
        title="Engineering intelligence, at a glance."
        description="Navigate repositories, commit risk briefings, file explorers, and planned model explainability views from one editorial workspace."
        badge={
          <span className="inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/80 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase">
            <span
              className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]"
              aria-hidden="true"
            />
            Demo workspace · Illustrative shell
          </span>
        }
      />

      {/* Repository Summary Panel + Recent Activity Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Repository Summary Panel (Dark Obsidian Editorial Surface) */}
        <section
          aria-label="Repository summary"
          className="obsidian-grid-bg flex flex-col justify-between border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8] lg:col-span-5"
        >
          <div>
            <div className="flex items-center justify-between gap-2 border-b border-[#31322C] pb-4">
              <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
                Active Repository Summary
              </span>
              <span
                className="border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase"
                style={{
                  color: repoTierStyle.text,
                  borderColor: repoTierStyle.border,
                  backgroundColor: repoTierStyle.bg,
                }}
              >
                {selectedRepo.illustrativeRisk} · Demo
              </span>
            </div>

            <div className="mt-5">
              <p className="font-[var(--font-mono-code)] text-[18px] font-medium text-[#F3F1E8]">
                {selectedRepo.owner} / {selectedRepo.name}
              </p>
              <p className="mt-2 text-[13.5px] leading-relaxed text-[#A8A69E]">
                {selectedRepo.lastCommitSummary}
              </p>
            </div>

            <dl className="mt-6 grid grid-cols-2 gap-3 border-t border-[#31322C] pt-5 font-[var(--font-mono-label)] text-[11px]">
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">Branch</dt>
                <dd className="mt-1 inline-flex items-center gap-1.5 text-[#F3F1E8]">
                  <GitBranch className="h-3.5 w-3.5 text-[#C65E3D]" />
                  {selectedRepo.branch}
                </dd>
              </div>
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">
                  Latest Commit
                </dt>
                <dd className="mt-1 font-[var(--font-mono-code)] text-[#F3F1E8]">
                  {selectedRepo.lastCommit}
                </dd>
              </div>
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">
                  Files Tracked
                </dt>
                <dd className="mt-1 text-[#F3F1E8]">
                  {selectedRepo.filesTracked} modules
                </dd>
              </div>
              <div className="border border-[#31322C] bg-[#232420] p-3">
                <dt className="text-[9.5px] text-[#77766F] uppercase">
                  Commits Indexed
                </dt>
                <dd className="mt-1 text-[#F3F1E8]">
                  {selectedRepo.commitsIndexed.toLocaleString()}
                </dd>
              </div>
            </dl>
          </div>

          <div className="mt-6 flex items-center justify-between border-t border-[#31322C] pt-4 font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
            <span>Primary: {selectedRepo.primaryLanguage}</span>
            <span>Simulated placeholder data</span>
          </div>
        </section>

        {/* Recent Activity Preview */}
        <section
          aria-label="Recent activity preview"
          className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-6 lg:col-span-7"
        >
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-4">
              <div>
                <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
                  Recent Activity Preview
                </span>
                <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
                  Illustrative Commit Stream
                </h2>
              </div>
              <Link
                to="/app/history"
                className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#C65E3D] uppercase transition-colors hover:text-[#A94C31]"
              >
                <span>History</span>
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>

            <div className="mt-4 divide-y divide-[#D8D4C8]">
              {selectedRepo.recentActivity.map((item) => {
                const badge = TIER_STYLES[item.tier];
                return (
                  <div
                    key={item.id}
                    className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2.5">
                        <span className="font-[var(--font-mono-code)] text-[12px] font-medium text-[#C65E3D]">
                          {item.commit}
                        </span>
                        <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                          {item.author} · {item.timestamp}
                        </span>
                      </div>
                      <p className="mt-1 truncate text-[13.5px] text-[#191A17]">
                        {item.message}
                      </p>
                    </div>

                    <span
                      className="w-fit shrink-0 border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase"
                      style={{
                        color: badge.text,
                        borderColor: badge.border,
                        backgroundColor: badge.bg,
                      }}
                    >
                      {item.tier}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-4 border-t border-[#D8D4C8] pt-3.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            Full repository analytics and interactive commit feeds arrive in Phase 4.
          </div>
        </section>
      </div>

      {/* Quick Navigation Cards */}
      <section aria-label="Quick navigation">
        <div className="mb-4 flex items-center justify-between">
          <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.16em] text-[#77766F] uppercase">
            Quick Workspace Routes
          </span>
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            Phase 3 Shell Navigation
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {OVERVIEW_QUICK_ACTIONS.map((action, index) => {
            const Icon = ACTION_ICONS[index];
            return (
              <Link
                key={action.to}
                to={action.to}
                className="group flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 transition-colors duration-150 hover:border-[#C65E3D] hover:bg-[#EAE7DC]/55"
              >
                <div>
                  <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
                    <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
                      {action.index}
                    </span>
                    <Icon
                      className="h-4 w-4 text-[#77766F] transition-colors group-hover:text-[#C65E3D]"
                      strokeWidth={1.75}
                    />
                  </div>
                  <h3 className="mt-4 font-[var(--font-serif)] text-2xl leading-snug text-[#191A17]">
                    {action.title}
                  </h3>
                  <p className="mt-2 text-[13.5px] leading-relaxed text-[#77766F]">
                    {action.description}
                  </p>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-[#D8D4C8] pt-3 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase">
                  <span>{action.tag}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-[#77766F] transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-[#C65E3D]" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
