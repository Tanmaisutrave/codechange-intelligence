import { FolderGit2 } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function RepositoriesPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/repositories'];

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
        icon={FolderGit2}
        eyebrow="Repository Registry"
        title="GitHub repository ingestion is scheduled next."
        description="In upcoming phases, this surface will manage GitHub App connections, branch indexing depth, and scheduled commit metric extraction."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        plannedCapabilities={[
          'GitHub repository selection & OAuth connection',
          'Branch indexing status & commit window config',
          'Initial churn & AST baseline calibration',
          'Multi-repository workspace switching',
        ]}
      />
    </div>
  );
}
