import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { LogOut, SlidersHorizontal, User } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';

export function UserMenu() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const prefersReducedMotion = useReducedMotion();
  const { user, logout } = useAuth();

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

  const handleNavigate = (path: string) => {
    setOpen(false);
    navigate(path);
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label="Open user menu"
        className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[2px] border border-[#31322C] bg-[#1B1C19] font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.08em] text-[#F3F1E8] transition-colors hover:border-[#C65E3D]"
      >
        {(user?.login?.slice(0, 2) || 'GH').toUpperCase()}
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: prefersReducedMotion ? 0.08 : 0.16 }}
            role="menu"
            aria-label="Account menu"
            className="absolute right-0 z-50 mt-2 w-56 border border-[#D8D4C8] bg-[#F3F1E8] shadow-sm"
          >
            <div className="border-b border-[#D8D4C8] bg-[#EAE7DC]/60 px-3.5 py-2.5">
              <p className="text-[12.5px] font-medium text-[#191A17]">
                {user?.name || user?.login || 'GitHub User'}
              </p>
              <p className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                @{user?.login || 'unknown'}
              </p>
            </div>

            <div className="p-1">
              <button
                type="button"
                role="menuitem"
                onClick={() => handleNavigate('/app/settings')}
                className="flex w-full cursor-pointer items-center gap-2.5 px-3 py-2 text-left text-[13px] text-[#191A17] transition-colors hover:bg-[#EAE7DC]/70 hover:text-[#C65E3D]"
              >
                <User className="h-3.5 w-3.5 text-[#77766F]" />
                <span>Profile</span>
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => handleNavigate('/app/settings')}
                className="flex w-full cursor-pointer items-center gap-2.5 px-3 py-2 text-left text-[13px] text-[#191A17] transition-colors hover:bg-[#EAE7DC]/70 hover:text-[#C65E3D]"
              >
                <SlidersHorizontal className="h-3.5 w-3.5 text-[#77766F]" />
                <span>Preferences</span>
              </button>
            </div>

            <div className="border-t border-[#D8D4C8] p-1">
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  void logout().finally(() => navigate('/login'));
                }}
                className="flex w-full cursor-pointer items-center justify-between px-3 py-2 text-left text-[13px] text-[#77766F] transition-colors hover:bg-[#EAE7DC]/70 hover:text-[#191A17]"
              >
                <span className="inline-flex items-center gap-2.5">
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Sign out</span>
                </span>
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
