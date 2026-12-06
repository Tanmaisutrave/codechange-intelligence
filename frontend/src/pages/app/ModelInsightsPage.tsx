import { Sparkles } from 'lucide-react';
import { EmptyState } from '../../components/app/EmptyState';
import { PageHeader } from '../../components/app/PageHeader';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function ModelInsightsPage() {
  const { selectedRepo } = useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/model-insights'];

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
        icon={Sparkles}
        eyebrow="SHAP & Model Transparency"
        title="Global model explainability views are coming in the next phase."
        description="Inspect global SHAP feature importance, calibration diagnostics, and planned Random Forest / XGBoost evaluation summaries."
        repositoryLabel={`${selectedRepo.owner}/${selectedRepo.name}`}
        plannedCapabilities={[
          'Global SHAP summary & beeswarm attributions',
          'Precision-recall & threshold calibration curves',
          'Feature drift monitoring across commit windows',
          'Per-metric sensitivity & stability breakdowns',
        ]}
      />
    </div>
  );
}
