import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { X } from 'lucide-react';
import { useEffect } from 'react';
import { EditorialButton } from '../common/EditorialButton';

interface ConfirmationDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmationDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  onConfirm,
  onCancel,
}: ConfirmationDialogProps) {
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCancel();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [open, onCancel]);

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-dialog-title"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.16 }}
            onClick={onCancel}
            className="fixed inset-0 bg-[#191A17]/55 backdrop-blur-[2px]"
          />

          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 6 }}
            transition={{ duration: prefersReducedMotion ? 0.08 : 0.2 }}
            className="relative z-10 w-full max-w-md border border-[#D8D4C8] bg-[#F3F1E8] p-6"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#D8D4C8] pb-3.5">
              <h2
                id="confirm-dialog-title"
                className="font-[var(--font-serif)] text-2xl text-[#191A17]"
              >
                {title}
              </h2>
              <button
                type="button"
                onClick={onCancel}
                aria-label="Close confirmation dialog"
                className="cursor-pointer border border-[#D8D4C8] p-1 text-[#77766F] hover:border-[#191A17] hover:text-[#191A17]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="mt-4 text-[14px] leading-relaxed text-[#77766F]">
              {description}
            </p>

            <div className="mt-6 flex flex-col-reverse gap-2.5 sm:flex-row sm:justify-end">
              <EditorialButton variant="secondary" size="sm" onClick={onCancel}>
                {cancelLabel}
              </EditorialButton>
              <EditorialButton variant="primary" size="sm" onClick={onConfirm}>
                {confirmLabel}
              </EditorialButton>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
