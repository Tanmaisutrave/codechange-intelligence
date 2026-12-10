import { motion, useReducedMotion } from 'framer-motion';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { AppSidebar } from '../components/app/AppSidebar';
import { AppTopbar } from '../components/app/AppTopbar';
import type { DemoRepository } from '../data/appShellData';
import { fetchRepositories } from '../services/repositoryService';
import type { RepositorySummaryItem } from '../types/api';
import type { WorkspaceOutletContext } from './workspaceContext';

const REPO_STORAGE_KEY = 'cc_selected_repo_id';

const FALLBACK_SHELL_REPO: DemoRepository = {
  id: 'fastapi',
  name: 'fastapi',
  owner: 'fastapi',
  branch: 'master',
  lastCommit: '—',
  lastCommitSummary: 'Loading indexed repository metadata from backend...',
  filesTracked: 0,
  commitsIndexed: 0,
  illustrativeRisk: 'Low',
  illustrativeScore: 0,
  primaryLanguage: 'Python',
  recentActivity: [],
};

function mapBackendRepoToShell(item: RepositorySummaryItem): DemoRepository {
  const parts = item.full_name.split('/');
  const owner = parts.length > 1 ? parts[0] : item.repository_id;
  const name = parts.length > 1 ? parts[1] : item.full_name;
  const statusLabel = item.indexing_status ?? 'ready';
  const summarySuffix =
    statusLabel === 'ready'
      ? `Indexed ${item.commits_count.toLocaleString()} commits${item.model_ready ? ' · ML model ready' : ''}`
      : `Indexing status: ${statusLabel}`;
  return {
    id: item.repository_id,
    name,
    owner,
    branch: item.default_branch ?? 'main',
    lastCommit: item.head_sha ? item.head_sha.slice(0, 10) : '—',
    lastCommitSummary: summarySuffix,
    filesTracked: 0,
    commitsIndexed: item.commits_count,
    illustrativeRisk: 'Low',
    illustrativeScore: 0,
    primaryLanguage: item.language ?? 'Unknown',
    recentActivity: [],
  };
}

export function AppLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [backendRepositories, setBackendRepositories] = useState<RepositorySummaryItem[]>([]);
  // Initialize loading=true so the first render shows a loading state without
  // any in-effect setState call, which avoids the set-state-in-effect lint warning.
  const [reposLoading, setReposLoading] = useState(true);
  const [reposError, setReposError] = useState<unknown>(null);
  const [selectedRepoId, setSelectedRepoId] = useState<string>(() => {
    try {
      return window.sessionStorage.getItem(REPO_STORAGE_KEY) || 'fastapi';
    } catch {
      return 'fastapi';
    }
  });

  const { pathname } = useLocation();
  const prefersReducedMotion = useReducedMotion();

  const loadRepositories = useCallback(async () => {
    setReposLoading(true);
    setReposError(null);
    try {
      const res = await fetchRepositories();
      setBackendRepositories(res.repositories);
    } catch (err) {
      setReposError(err);
    } finally {
      setReposLoading(false);
    }
  }, []);

  // oxlint traces into loadRepositories which calls setReposLoading(true); the
  // pattern is intentional — async data fetch triggered on mount/refresh.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void loadRepositories();
  }, [loadRepositories]);

  const shellRepositories = useMemo(() => {
    if (backendRepositories.length > 0) {
      return backendRepositories.map(mapBackendRepoToShell);
    }
    return [FALLBACK_SHELL_REPO];
  }, [backendRepositories]);

  const selectedRepo = useMemo(() => {
    return (
      shellRepositories.find((r) => r.id === selectedRepoId) ??
      shellRepositories[0] ??
      FALLBACK_SHELL_REPO
    );
  }, [selectedRepoId, shellRepositories]);

  const handleSelectRepo = (repo: DemoRepository) => {
    setSelectedRepoId(repo.id);
    try {
      window.sessionStorage.setItem(REPO_STORAGE_KEY, repo.id);
    } catch {
      // ignore storage restrictions
    }
  };

  return (
    <div className="flex min-h-screen bg-[#F3F1E8] text-[#191A17]">
      <a
        href="#workspace-main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:border focus:border-[#C65E3D] focus:bg-[#F3F1E8] focus:px-4 focus:py-2 focus:text-sm focus:text-[#191A17]"
      >
        Skip to workspace content
      </a>

      <AppSidebar
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <AppTopbar
          repositories={shellRepositories}
          selectedRepo={selectedRepo}
          onSelectRepo={handleSelectRepo}
          onOpenMobileNav={() => setMobileOpen(true)}
        />

        <main
          id="workspace-main"
          className="flex-1 px-4 py-7 sm:px-6 sm:py-9 lg:px-8"
        >
          <motion.div
            key={pathname}
            initial={prefersReducedMotion ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto max-w-[1200px]"
          >
            <Outlet
              context={
                {
                  selectedRepo,
                  setSelectedRepo: handleSelectRepo,
                  backendRepositories,
                  reposLoading,
                  reposError,
                  refreshRepositories: loadRepositories,
                } satisfies WorkspaceOutletContext
              }
            />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
