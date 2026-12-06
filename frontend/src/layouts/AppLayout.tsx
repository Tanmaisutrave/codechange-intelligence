import { motion, useReducedMotion } from 'framer-motion';
import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { AppSidebar } from '../components/app/AppSidebar';
import { AppTopbar } from '../components/app/AppTopbar';
import { DEMO_REPOSITORIES, type DemoRepository } from '../data/appShellData';
import type { WorkspaceOutletContext } from './workspaceContext';

export function AppLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [selectedRepo, setSelectedRepo] = useState<DemoRepository>(
    DEMO_REPOSITORIES[0],
  );
  const { pathname } = useLocation();
  const prefersReducedMotion = useReducedMotion();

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
          repositories={DEMO_REPOSITORIES}
          selectedRepo={selectedRepo}
          onSelectRepo={setSelectedRepo}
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
            <Outlet context={{ selectedRepo, setSelectedRepo } satisfies WorkspaceOutletContext} />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
