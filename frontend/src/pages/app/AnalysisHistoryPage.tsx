import { History } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function AnalysisHistoryPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/history'];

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
        icon={History}
        eyebrow="Historical Audit Log"
        title="Analysis history and report exports arrive in the next phase."
        description="Track historical risk scores over time, compare branch trends, and download structured engineering risk briefs."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        plannedCapabilities={[
          'Chronological risk evaluation log by branch',
          'Week-over-week defect-risk trend lines',
          'Exportable JSON & Markdown risk reports',
          'Reviewer sign-off & verification audit trail',
        ]}
      />
    </div>
  );
}
