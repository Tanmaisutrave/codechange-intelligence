import {
  AlertTriangle,
  FileSearch,
  FolderGit2,
  GitCommit,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { CommitActivityChart } from '../../components/dashboard/CommitActivityChart';
import { DashboardHeader } from '../../components/dashboard/DashboardHeader';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { HighRiskFilesTable } from '../../components/dashboard/HighRiskFilesTable';
import { MetricCard } from '../../components/dashboard/MetricCard';
import { QuickActionCard } from '../../components/dashboard/QuickActionCard';
import { RecentAnalysisList } from '../../components/dashboard/RecentAnalysisList';
import { RiskDistributionChart } from '../../components/dashboard/RiskDistributionChart';
import { RiskTrendChart } from '../../components/dashboard/RiskTrendChart';
import {
  DASHBOARD_QUICK_ACTIONS,
  REPO_DASHBOARD_DATA,
  type DateRangeKey,
} from '../../data/dashboardData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

const QUICK_ACTION_ICONS = [FolderGit2, GitCommit, FileSearch, Sparkles];

export function AppOverviewPage() {
  const { selectedRepo } = useWorkspaceContext();
  const [dateRange, setDateRange] = useState<DateRangeKey>('30d');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);
  const refreshTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (refreshTimerRef.current !== null) {
        window.clearTimeout(refreshTimerRef.current);
      }
    };
  }, []);

  const handleRefresh = () => {
    if (isRefreshing) return;
    setIsRefreshing(true);
    refreshTimerRef.current = window.setTimeout(() => {
      setIsRefreshing(false);
      setRefreshCount((prev) => prev + 1);
    }, 450);
  };

  const repoData =
    REPO_DASHBOARD_DATA[selectedRepo.id] ?? REPO_DASHBOARD_DATA['payment-service'];
  const activeSlice = repoData.ranges[dateRange];
  const { metrics } = activeSlice;

  const scoreTone =
    metrics.overallRiskScore >= 70
      ? 'danger'
      : metrics.overallRiskScore >= 45
        ? 'warning'
        : 'success';

  const commitDeltaLabel =
    metrics.commitsDeltaPercent >= 0
      ? `+${metrics.commitsDeltaPercent}% vs prev`
      : `${metrics.commitsDeltaPercent}% vs prev`;

  return (
    <div className="space-y-8">
      {/* A. Dashboard Header + Demo Data Notice */}
      <div className="space-y-4">
        <DashboardHeader
          selectedRepo={selectedRepo}
          dateRange={dateRange}
          onChangeDateRange={setDateRange}
          onRefresh={handleRefresh}
          isRefreshing={isRefreshing}
        />

        <DemoDataNotice
          lastRefreshedLabel={
            refreshCount > 0
              ? `Demo view synced (${refreshCount})`
              : 'Simulated baseline'
          }
        />
      </div>

      {/* B. Key Risk Metrics */}
      <section aria-label="Key risk metrics">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label="Overall Risk Score"
            value={String(metrics.overallRiskScore)}
            subValue="/100"
            statusText={metrics.riskStatus}
            statusTone={scoreTone}
            footnote={metrics.riskDeltaLabel}
            icon={ShieldAlert}
            progressPercent={metrics.overallRiskScore}
            dark
          />

          <MetricCard
            label="Commits Analyzed"
            value={metrics.commitsAnalyzed.toLocaleString()}
            statusText={commitDeltaLabel}
            statusTone={metrics.commitsDeltaPercent >= 0 ? 'neutral' : 'success'}
            footnote={`Window: ${dateRange.toUpperCase()}`}
            icon={GitCommit}
            sparkline={metrics.commitsSparkline}
          />

          <MetricCard
            label="Files at High Risk"
            value={String(metrics.filesAtHighRisk)}
            statusText={metrics.filesAtHighRisk >= 12 ? 'Attention' : 'Contained'}
            statusTone={metrics.filesAtHighRisk >= 12 ? 'warning' : 'success'}
            footnote={metrics.highRiskFilesNote}
            icon={AlertTriangle}
          />

          <MetricCard
            label="Changes Requiring Review"
            value={String(metrics.changesRequiringReview)}
            statusText="Review Priority"
            statusTone={metrics.changesRequiringReview >= 10 ? 'danger' : 'neutral'}
            footnote={metrics.reviewPriorityNote}
            icon={FileSearch}
          />
        </div>
      </section>

      {/* C. Risk Distribution + D. Commit Activity & Risk Trend */}
      <section aria-label="Risk distribution and activity trends">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <RiskDistributionChart
              distribution={activeSlice.distribution}
              interpretation={activeSlice.distributionInterpretation}
              totalCommits={metrics.commitsAnalyzed}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:col-span-8">
            <CommitActivityChart series={activeSlice.series} />
            <RiskTrendChart series={activeSlice.series} />
          </div>
        </div>
      </section>

      {/* E. High-Risk Files Table + F. Recent Analysis Activity */}
      <section aria-label="Files and recent commit analysis">
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <div className="xl:col-span-7">
            <HighRiskFilesTable files={repoData.highRiskFiles} />
          </div>
          <div className="xl:col-span-5">
            <RecentAnalysisList analyses={repoData.recentAnalyses} />
          </div>
        </div>
      </section>

      {/* G. Quick Actions */}
      <section aria-label="Quick actions">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.16em] text-[#77766F] uppercase">
            Quick Actions
          </span>
          <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
            Explore workspace modules
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {DASHBOARD_QUICK_ACTIONS.map((action, idx) => (
            <QuickActionCard
              key={action.to}
              to={action.to}
              index={action.index}
              title={action.title}
              description={action.description}
              ctaLabel={action.ctaLabel}
              icon={QUICK_ACTION_ICONS[idx]}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
