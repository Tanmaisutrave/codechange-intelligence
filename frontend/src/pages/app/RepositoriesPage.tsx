import { Plus } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { AddRepositoryModal } from '../../components/repositories/AddRepositoryModal';
import { RecentScansPanel } from '../../components/repositories/RecentScansPanel';
import { RepositoryDetailPanel } from '../../components/repositories/RepositoryDetailPanel';
import { RepositoryListPanel } from '../../components/repositories/RepositoryListPanel';
import { DEMO_REPOSITORIES } from '../../data/appShellData';
import {
  INITIAL_RECENT_SCANS,
  INITIAL_REPOSITORIES,
  scoreToRiskTier,
  type RepositoryRecord,
  type RepositoryScanRecord,
} from '../../data/repositoryData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function RepositoriesPage() {
  const { selectedRepo, setSelectedRepo } = useWorkspaceContext();
  const [repositories, setRepositories] =
    useState<RepositoryRecord[]>(INITIAL_REPOSITORIES);
  const [customRepoId, setCustomRepoId] = useState<string | null>(null);
  const [selectedBranches, setSelectedBranches] = useState<Record<string, string>>(
    () =>
      Object.fromEntries(
        INITIAL_REPOSITORIES.map((repo) => [repo.id, repo.defaultBranch]),
      ),
  );
  const [recentScans, setRecentScans] =
    useState<RepositoryScanRecord[]>(INITIAL_RECENT_SCANS);
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [addedBanner, setAddedBanner] = useState<string | null>(null);
  const [scanPhase, setScanPhase] = useState<'idle' | 'scanning' | 'complete'>('idle');
  const [scanProgressLabel, setScanProgressLabel] = useState('');
  const timersRef = useRef<number[]>([]);

  useEffect(() => {
    return () => {
      timersRef.current.forEach((id) => window.clearTimeout(id));
    };
  }, []);

  const currentRepo =
    repositories.find((r) => r.id === (customRepoId ?? selectedRepo.id)) ??
    repositories[0];
  const currentBranch =
    selectedBranches[currentRepo.id] ?? currentRepo.defaultBranch;

  const handleSelectRepo = (repoId: string) => {
    setScanPhase('idle');
    const matchingWorkspaceRepo = DEMO_REPOSITORIES.find((r) => r.id === repoId);
    if (matchingWorkspaceRepo) {
      setCustomRepoId(null);
      setSelectedRepo(matchingWorkspaceRepo);
    } else {
      setCustomRepoId(repoId);
    }
  };

  const handleSimulateScan = () => {
    if (scanPhase === 'scanning') return;
    timersRef.current.forEach((id) => window.clearTimeout(id));
    timersRef.current = [];

    setScanPhase('scanning');
    setScanProgressLabel(
      `Simulating commit & AST metric extraction for ${currentRepo.name} (${currentBranch})...`,
    );

    const t1 = window.setTimeout(() => {
      setScanProgressLabel(
        `Evaluating simulated risk distribution across ${currentRepo.fileCount} files...`,
      );
    }, 550);

    const t2 = window.setTimeout(() => {
      const scanRecord: RepositoryScanRecord = {
        id: `scan-sim-${Date.now()}`,
        repoId: currentRepo.id,
        repositoryName: currentRepo.name,
        branch: currentBranch,
        date: 'Just now',
        filesAnalyzed: currentRepo.fileCount,
        riskScore: currentRepo.overallRiskScore,
        status:
          currentRepo.overallRiskScore >= 70
            ? 'Flagged (Demo)'
            : 'Completed (Demo)',
      };

      setRepositories((prev) =>
        prev.map((repo) =>
          repo.id === currentRepo.id
            ? {
                ...repo,
                lastScanDate: 'Just now (Demo)',
                commitsAnalyzed: repo.commitsAnalyzed + 1,
                previousScans: [scanRecord, ...repo.previousScans].slice(0, 4),
              }
            : repo,
        ),
      );
      setRecentScans((prev) => [scanRecord, ...prev].slice(0, 6));
      setScanPhase('complete');
      setScanProgressLabel(
        `Simulated scan complete for ${currentRepo.name} (${currentBranch}) — UI updated locally.`,
      );
    }, 1250);

    timersRef.current = [t1, t2];
  };

  const handleAddDemoRepository = ({
    url,
    name,
  }: {
    url: string;
    name: string;
  }) => {
    const cleanSlug = name.toLowerCase().replace(/[^a-z0-9-_]/g, '-') || 'demo-repo';
    const uniqueId = `${cleanSlug}-${Date.now()}`;
    const urlParts = url.replace(/\/$/, '').split('/');
    const owner = urlParts[urlParts.length - 2] || 'demo-org';

    const newRepo: RepositoryRecord = {
      id: uniqueId,
      name,
      owner,
      language: 'TypeScript',
      defaultBranch: 'main',
      branches: ['main', 'develop'],
      fileCount: 42,
      commitsAnalyzed: 64,
      lastScanDate: 'Pending (Demo)',
      overallRiskScore: 46,
      riskStatus: scoreToRiskTier(46),
      healthLabel: 'Moderate',
      isUserAddedDemo: true,
      latestCommit: {
        hash: 'a10c4f2',
        message: 'chore: initial simulated repository placeholder',
        author: 'demo.user',
        timestamp: 'Just added',
      },
      riskDistribution: {
        critical: 1,
        high: 4,
        medium: 14,
        low: 23,
      },
      highRiskFiles: [
        { path: 'src/payments/PaymentService.ts', riskScore: 88, riskTier: 'Critical' },
      ],
      previousScans: [
        {
          id: `scan-init-${Date.now()}`,
          repoId: uniqueId,
          repositoryName: name,
          branch: 'main',
          date: 'Just added',
          filesAnalyzed: 42,
          riskScore: 46,
          status: 'Completed (Demo)',
        },
      ],
    };

    setRepositories((prev) => [newRepo, ...prev]);
    setSelectedBranches((prev) => ({ ...prev, [uniqueId]: 'main' }));
    setCustomRepoId(uniqueId);
    setScanPhase('idle');
    setAddedBanner(
      `Added simulated demo repository "${owner}/${name}" locally (no GitHub API connection made).`,
    );
  };

  return (
    <div className="space-y-8">
      <PageHeader
        index="01"
        label="Repository Intelligence"
        title="Repository Analyzer"
        description="Inspect connected repositories, evaluate code-change risk distributions, and trigger simulated branch scans."
        badge={
          <EditorialButton
            variant="primary"
            size="md"
            onClick={() => setAddModalOpen(true)}
          >
            <Plus className="h-4 w-4" />
            <span>Add Repository</span>
          </EditorialButton>
        }
      />

      <DemoDataNotice lastRefreshedLabel="Simulated repository registry" />

      {addedBanner && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 border border-[#72947B]/50 bg-[#72947B]/12 px-4 py-3 text-[13px] text-[#191A17]"
        >
          <span>{addedBanner}</span>
          <button
            type="button"
            onClick={() => setAddedBanner(null)}
            className="cursor-pointer font-[var(--font-mono-label)] text-[10.5px] uppercase text-[#77766F] hover:text-[#191A17]"
          >
            Dismiss
          </button>
        </div>
      )}

      <RepositoryListPanel
        repositories={repositories}
        selectedRepoId={currentRepo.id}
        onSelectRepo={handleSelectRepo}
      />

      <RepositoryDetailPanel
        repository={currentRepo}
        selectedBranch={currentBranch}
        onSelectBranch={(branch) =>
          setSelectedBranches((prev) => ({ ...prev, [currentRepo.id]: branch }))
        }
        onSimulateScan={handleSimulateScan}
        scanPhase={scanPhase}
        scanProgressLabel={scanProgressLabel}
      />

      <RecentScansPanel scans={recentScans} />

      <AddRepositoryModal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        onAddDemoRepository={handleAddDemoRepository}
      />
    </div>
  );
}
