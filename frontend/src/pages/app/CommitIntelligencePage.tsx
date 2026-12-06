import { GitCommit } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function CommitIntelligencePage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/commits'];

  return (
    <div className="space-y-8">
      <PageHeader
        index={meta.sectionIndex}
        label={meta.sectionLabel}
        title={meta.title}
        description={meta.description}
        badge={
          <span className="border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Demo Shell · Phase 3
          </span>
        }
      />

      <EmptyState
        icon={GitCommit}
        eyebrow="Commit Intelligence"
        title="Commit-level defect scoring opens in the next phase."
        description="Inspect individual commits, diff complexity deltas, and local risk classifications once the analytical workspace views are implemented."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name} (${selectedRepo.lastCommit})`}
        plannedCapabilities={[
          'Commit risk queue filtered by Low / Medium / High',
          'Inline unified diff & complexity delta inspector',
          'Per-commit TreeSHAP attribution breakdown',
          'Targeted testing recommendations for reviewers',
        ]}
      />
    </div>
  );
}
