import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '../../components/app/PageHeader';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { EvaluationMetricsGrid } from '../../components/model-insights/EvaluationMetricsGrid';
import { GlobalFeatureImportance } from '../../components/model-insights/GlobalFeatureImportance';
import { ModelOverviewCard } from '../../components/model-insights/ModelOverviewCard';
import { ModelPerformanceCharts } from '../../components/model-insights/ModelPerformanceCharts';
import { ShapExplanation } from '../../components/model-insights/ShapExplanation';

export function ModelInsightsPage() {
  const [searchParams] = useSearchParams();
  const commitParam = searchParams.get('commit');

  return (
    <div className="space-y-8">
      <PageHeader
        index="05"
        label="SHAP & Model Transparency"
        title="Model Intelligence"
        description="Understand the performance, behavior and reliability of the risk prediction model."
        badge={
          <span className="border border-[#D99442]/45 bg-[#D99442]/12 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#D99442] uppercase">
            Demo / Not Connected
          </span>
        }
      />

      <DemoDataNotice lastRefreshedLabel="Illustrative model & SHAP baseline" />

      <ModelOverviewCard />

      <EvaluationMetricsGrid />

      <ModelPerformanceCharts />

      <GlobalFeatureImportance />

      <ShapExplanation key={commitParam ?? 'default'} initialCommitHash={commitParam} />
    </div>
  );
}
