import { Network } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function DependencyGraphPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/dependencies'];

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
        icon={Network}
        eyebrow="Blast Radius Topology"
        title="Full dependency graph exploration arrives next."
        description="Trace directed import relationships, co-change edges, and downstream exposure when high-centrality modules are modified."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        plannedCapabilities={[
          'Interactive multi-hop import & call graph',
          'Blast-radius highlighting for modified targets',
          'Co-change entropy & coupling centrality metrics',
          'Submodule filtering by risk classification',
        ]}
      />
    </div>
  );
}
