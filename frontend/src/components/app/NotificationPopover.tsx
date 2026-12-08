import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Bell, CheckCheck } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { DEMO_NOTIFICATIONS, type DemoNotification } from '../../data/appShellData';

const STATUS_COLORS: Record<DemoNotification['status'], string> = {
  high: '#D95749',
  warning: '#D99442',
  info: '#72947B',
};

export function NotificationPopover() {
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] =
    useState<DemoNotification[]>(DEMO_NOTIFICATIONS);
  const containerRef = useRef<HTMLDivElement>(null);
  const prefersReducedMotion = useReducedMotion();

  const unreadCount = notifications.filter((item) => item.unread).length;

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

  const markAllRead = () => {
    setNotifications((prev) => prev.map((item) => ({ ...item, unread: false })));
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={`Notifications (${unreadCount} unread)`}
        className="relative inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-[2px] border border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
      >
        <Bell className="h-4 w-4" strokeWidth={1.75} />
        {unreadCount > 0 && (
          <span
            aria-hidden="true"
            className="absolute top-1.5 right-1.5 h-1.5 w-1.5 rounded-full bg-[#C65E3D]"
          />
        )}
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: prefersReducedMotion ? 0.08 : 0.16 }}
            role="dialog"
            aria-label="Workspace notifications"
            className="absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] border border-[#D8D4C8] bg-[#F3F1E8] shadow-sm"
          >
            <div className="flex items-center justify-between border-b border-[#D8D4C8] bg-[#EAE7DC]/60 px-4 py-2.5">
              <span className="font-[var(--font-mono-label)] text-[10.5px] font-medium tracking-[0.14em] text-[#191A17] uppercase">
                Signals ({unreadCount})
              </span>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={markAllRead}
                  className="inline-flex cursor-pointer items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] hover:text-[#A94C31]"
                >
                  <CheckCheck className="h-3 w-3" />
                  <span>Mark read</span>
                </button>
              )}
            </div>

            <div className="divide-y divide-[#D8D4C8]">
              {notifications.map((item) => (
                <div
                  key={item.id}
                  className={`px-4 py-3 ${
                    item.unread ? 'bg-[#F3F1E8]' : 'bg-[#EAE7DC]/30'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="h-1.5 w-1.5 shrink-0 rounded-full"
                        style={{ backgroundColor: STATUS_COLORS[item.status] }}
                        aria-hidden="true"
                      />
                      <p className="text-[12.5px] font-medium text-[#191A17]">
                        {item.title}
                      </p>
                    </div>
                    <span className="shrink-0 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                      {item.timestamp}
                    </span>
                  </div>
                  <p className="mt-1 pl-3.5 text-[12px] leading-relaxed text-[#77766F]">
                    {item.detail}
                  </p>
                </div>
              ))}
            </div>

            <div className="border-t border-[#D8D4C8] bg-[#EAE7DC]/40 px-4 py-2 font-[var(--font-mono-label)] text-[9.5px] tracking-[0.1em] text-[#77766F] uppercase">
              DEMO DATA · Illustrative alert feed (not connected to live webhooks)
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
