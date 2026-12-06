import { Menu } from 'lucide-react';
import { useLocation } from 'react-router-dom';
import { APP_ROUTE_META, type DemoRepository } from '../../data/appShellData';
import { Breadcrumbs } from './Breadcrumbs';
import { NotificationPopover } from './NotificationPopover';
import { UserMenu } from './UserMenu';
import { WorkspaceSelector } from './WorkspaceSelector';

interface AppTopbarProps {
  repositories: DemoRepository[];
  selectedRepo: DemoRepository;
  onSelectRepo: (repo: DemoRepository) => void;
  onOpenMobileNav: () => void;
}

export function AppTopbar({
  repositories,
  selectedRepo,
  onSelectRepo,
  onOpenMobileNav,
}: AppTopbarProps) {
  const { pathname } = useLocation();
  const normalizedPath =
    pathname.endsWith('/') && pathname.length > 1
      ? pathname.slice(0, -1)
      : pathname;
  const routeMeta = APP_ROUTE_META[normalizedPath] ?? APP_ROUTE_META['/app'];

  return (
    <header className="sticky top-0 z-30 border-b border-[#D8D4C8] bg-[#F3F1E8]/95 backdrop-blur-sm">
      <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Left: Mobile Drawer Trigger + Breadcrumbs + Section Context */}
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileNav}
            aria-label="Open workspace navigation"
            className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D] lg:hidden"
          >
            <Menu className="h-4 w-4" />
          </button>

          <div className="min-w-0">
            <Breadcrumbs pathname={pathname} />
            <p className="hidden truncate text-[12px] text-[#77766F] sm:block">
              {routeMeta.sectionLabel} · {selectedRepo.owner}/{selectedRepo.name}
            </p>
          </div>
        </div>

        {/* Right: Workspace Selector + Notifications + User Menu */}
        <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
          <WorkspaceSelector
            repositories={repositories}
            selectedRepo={selectedRepo}
            onSelectRepo={onSelectRepo}
          />
          <NotificationPopover />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
