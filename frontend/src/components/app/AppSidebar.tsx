import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowLeft,
  FileSearch,
  FolderGit2,
  GitCommit,
  History,
  LayoutDashboard,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Sparkles,
  X,
} from 'lucide-react';
import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { BracketLogo, BrandMark } from '../common/BrandMark';
import { NavigationItem } from './NavigationItem';

interface AppSidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_GROUPS = [
  {
    label: 'Workspace',
    items: [
      { to: '/app', label: 'Overview', icon: LayoutDashboard, end: true },
      { to: '/app/repositories', label: 'Repositories', icon: FolderGit2 },
      { to: '/app/commits', label: 'Commit Intelligence', icon: GitCommit },
      { to: '/app/files', label: 'File Risk Explorer', icon: FileSearch },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      { to: '/app/dependencies', label: 'Dependency Graph', icon: Network },
      { to: '/app/model-insights', label: 'Model Insights', icon: Sparkles },
      { to: '/app/history', label: 'Analysis History', icon: History },
    ],
  },
  {
    label: 'Preferences',
    items: [{ to: '/app/settings', label: 'Settings', icon: Settings }],
  },
];

function SidebarContent({
  collapsed,
  onToggleCollapse,
  onNavigate,
  isMobile = false,
  onCloseMobile,
}: {
  collapsed: boolean;
  onToggleCollapse?: () => void;
  onNavigate?: () => void;
  isMobile?: boolean;
  onCloseMobile?: () => void;
}) {
  return (
    <div className="flex h-full flex-col bg-[#1B1C19] text-[#F3F1E8]">
      {/* Brand Area */}
      <div className="flex h-16 shrink-0 items-center justify-between border-b border-[#31322C] px-4">
        <Link
          to="/app"
          onClick={onNavigate}
          aria-label="CodeChange Intelligence Workspace"
          className="flex items-center focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#C65E3D]"
        >
          {collapsed && !isMobile ? (
            <BracketLogo className="h-7 w-7" />
          ) : (
            <BrandMark inverted />
          )}
        </Link>

        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation drawer"
            className="inline-flex cursor-pointer items-center justify-center border border-[#31322C] p-1.5 text-[#A8A69E] transition-colors hover:border-[#C65E3D] hover:text-[#F3F1E8]"
          >
            <X className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            className="hidden cursor-pointer items-center justify-center border border-[#31322C] p-1.5 text-[#A8A69E] transition-colors hover:border-[#C65E3D] hover:text-[#F3F1E8] lg:inline-flex"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-3.5 w-3.5" />
            ) : (
              <PanelLeftClose className="h-3.5 w-3.5" />
            )}
          </button>
        )}
      </div>

      {/* Workspace Indicator */}
      <div className="border-b border-[#31322C] px-4 py-3">
        {collapsed && !isMobile ? (
          <div
            title="Live ML Workspace"
            className="mx-auto flex h-6 w-6 items-center justify-center border border-[#31322C] bg-[#232420]"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]" />
          </div>
        ) : (
          <div className="flex items-center justify-between border border-[#31322C] bg-[#232420] px-2.5 py-1.5">
            <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D8D4C8] uppercase">
              <span className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]" aria-hidden="true" />
              <span>ML Workspace</span>
            </span>
            <span className="font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
              FastAPI
            </span>
          </div>
        )}
      </div>

      {/* Navigation Groups */}
      <nav
        aria-label="Workspace navigation"
        className="flex-1 space-y-6 overflow-y-auto px-3 py-5"
      >
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            {(!collapsed || isMobile) && (
              <p className="mb-2 px-3 font-[var(--font-mono-label)] text-[10px] font-medium tracking-[0.18em] text-[#77766F] uppercase">
                {group.label}
              </p>
            )}
            <div className="space-y-1">
              {group.items.map((item) => (
                <NavigationItem
                  key={item.to}
                  to={item.to}
                  label={item.label}
                  icon={item.icon}
                  end={item.end}
                  collapsed={collapsed && !isMobile}
                  onNavigate={onNavigate}
                />
              ))}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Return to Marketing Site */}
      <div className="border-t border-[#31322C] p-3">
        <Link
          to="/"
          onClick={onNavigate}
          title={collapsed && !isMobile ? 'Back to Marketing Site' : undefined}
          className={`flex items-center gap-2.5 rounded-[2px] border border-[#31322C] bg-[#161714] px-3 py-2 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E] transition-colors hover:border-[#C65E3D] hover:text-[#F3F1E8] ${
            collapsed && !isMobile ? 'justify-center px-2' : ''
          }`}
        >
          <ArrowLeft className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />
          {(!collapsed || isMobile) && <span>Marketing Site</span>}
        </Link>
      </div>
    </div>
  );
}

export function AppSidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: AppSidebarProps) {
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (!mobileOpen) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onCloseMobile();
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      {/* Desktop Collapsible Sidebar */}
      <aside
        aria-label="Sidebar"
        className={`hidden shrink-0 border-r border-[#31322C] bg-[#1B1C19] transition-[width] duration-200 lg:block ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">
          <SidebarContent
            collapsed={collapsed}
            onToggleCollapse={onToggleCollapse}
          />
        </div>
      </aside>

      {/* Mobile Slide-In Navigation Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.2 }}
              onClick={onCloseMobile}
              className="fixed inset-0 bg-[#191A17]/60 backdrop-blur-[2px]"
              aria-hidden="true"
            />

            <motion.aside
              initial={prefersReducedMotion ? { opacity: 0 } : { x: '-100%' }}
              animate={prefersReducedMotion ? { opacity: 1 } : { x: 0 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { x: '-100%' }}
              transition={{
                duration: prefersReducedMotion ? 0.1 : 0.24,
                ease: [0.22, 1, 0.36, 1],
              }}
              aria-label="Mobile navigation drawer"
              className="relative z-10 h-full w-72 max-w-[85vw] border-r border-[#31322C] bg-[#1B1C19]"
            >
              <SidebarContent
                collapsed={false}
                isMobile
                onCloseMobile={onCloseMobile}
                onNavigate={onCloseMobile}
              />
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
