import { Settings } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function SettingsPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/settings'];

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
        icon={Settings}
        eyebrow="Workspace Preferences"
        title="Workspace & threshold controls are coming in the next phase."
        description="Configure risk classification thresholds, GitHub webhook permissions, and team notification rules once workspace persistence is connected."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        statusLabel="Demo placeholder · Settings upcoming"
        plannedCapabilities={[
          'Custom Low / Medium / High score thresholds',
          'GitHub App authorization & repo scope controls',
          'PR comment & digest notification preferences',
          'Team member roles & audit access policies',
        ]}
      />
    </div>
  );
}
