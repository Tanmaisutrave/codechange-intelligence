import { FileSearch } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function FileRiskExplorerPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/files'];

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
        icon={FileSearch}
        eyebrow="File Risk Explorer"
        title="Module-level hotspot ranking is coming in the next phase."
        description="Explore files ranked by 30-day churn velocity, historical bug-fix frequency, and structural coupling across your active repository."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        plannedCapabilities={[
          'Ranked file explorer with risk bar indicators',
          '30-day & 90-day churn volatility timelines',
          'Author ownership & historical defect clustering',
          'Direct links to affected unit & integration specs',
        ]}
      />
    </div>
  );
}
