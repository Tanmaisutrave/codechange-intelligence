import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Check, ChevronDown, FolderGit2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { DemoRepository } from '../../data/appShellData';

interface WorkspaceSelectorProps {
  repositories: DemoRepository[];
  selectedRepo: DemoRepository;
  onSelectRepo: (repo: DemoRepository) => void;
}

const RISK_DOT_COLOR: Record<DemoRepository['illustrativeRisk'], string> = {
  High: '#D95749',
  Medium: '#D99442',
  Low: '#72947B',
};

export function WorkspaceSelector({
  repositories,
  selectedRepo,
  onSelectRepo,
}: WorkspaceSelectorProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const handlePointer = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handlePointer);
    window.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handlePointer);
      window.removeEventListener('keydown', handleKey);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-label="Select demo repository"
        className="inline-flex cursor-pointer items-center gap-2 rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/65 px-2.5 py-1.5 text-left transition-colors hover:border-[#C65E3D] sm:px-3"
      >
        <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />
        <span className="max-w-[110px] truncate font-[var(--font-mono-code)] text-[12px] font-medium text-[#191A17] sm:max-w-[160px]">
          {selectedRepo.name}
        </span>
        <span className="hidden rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F] md:inline-block">
          {selectedRepo.branch}
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 shrink-0 text-[#77766F] transition-transform duration-150 ${
            open ? 'rotate-180' : ''
          }`}
        />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: prefersReducedMotion ? 0.08 : 0.16 }}
            role="listbox"
            aria-label="Demo repositories"
            className="absolute right-0 z-50 mt-2 w-72 border border-[#D8D4C8] bg-[#F3F1E8] p-1.5 shadow-sm"
          >
            <div className="border-b border-[#D8D4C8] px-2.5 py-2">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                Illustrative Workspaces
              </span>
            </div>

            <div className="mt-1 space-y-0.5">
              {repositories.map((repo) => {
                const active = repo.id === selectedRepo.id;
                return (
                  <button
                    key={repo.id}
                    type="button"
                    role="option"
                    aria-selected={active}
                    onClick={() => {
                      onSelectRepo(repo);
                      setOpen(false);
                    }}
                    className={`flex w-full cursor-pointer items-center justify-between gap-2 px-2.5 py-2 text-left transition-colors ${
                      active
                        ? 'bg-[#EAE7DC] text-[#191A17]'
                        : 'text-[#191A17] hover:bg-[#EAE7DC]/55'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span
                          className="h-1.5 w-1.5 shrink-0 rounded-full"
                          style={{ backgroundColor: RISK_DOT_COLOR[repo.illustrativeRisk] }}
                          aria-hidden="true"
                        />
                        <span className="truncate font-[var(--font-mono-code)] text-[12px] font-medium">
                          {repo.name}
                        </span>
                      </div>
                      <span className="mt-0.5 block pl-3.5 font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                        {repo.owner} · {repo.branch} · {repo.lastCommit}
                      </span>
                    </div>
                    {active && <Check className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />}
                  </button>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
