import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { FolderGit2, X } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { EditorialButton } from '../common/EditorialButton';

interface AddRepositoryModalProps {
  open: boolean;
  onClose: () => void;
  onAddDemoRepository: (payload: { url: string; name: string }) => void;
}

export function AddRepositoryModal({
  open,
  onClose,
  onAddDemoRepository,
}: AddRepositoryModalProps) {
  const [repoUrl, setRepoUrl] = useState('');
  const [repoName, setRepoName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmedUrl = repoUrl.trim();
    const trimmedName = repoName.trim();

    if (!trimmedUrl) {
      setError('Enter a repository URL (for example, https://github.com/org/repo).');
      return;
    }
    if (!/^https?:\/\/.+\/.+/.test(trimmedUrl)) {
      setError('Please enter a valid HTTP(S) repository URL including owner and repository.');
      return;
    }
    const derivedName =
      trimmedName ||
      trimmedUrl.split('/').filter(Boolean).pop()?.replace(/\.git$/, '') ||
      'demo-repository';

    setError(null);
    onAddDemoRepository({ url: trimmedUrl, name: derivedName });
    setRepoUrl('');
    setRepoName('');
    onClose();
  };

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-repo-title"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.18 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#191A17]/55 backdrop-blur-[2px]"
          />

          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: prefersReducedMotion ? 0.08 : 0.22 }}
            className="relative z-10 w-full max-w-lg border border-[#D8D4C8] bg-[#F3F1E8] p-6 sm:p-7"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#D8D4C8] pb-4">
              <div className="flex items-center gap-3">
                <span className="inline-flex h-9 w-9 items-center justify-center border border-[#31322C] bg-[#1B1C19] text-[#C65E3D]">
                  <FolderGit2 className="h-4 w-4" />
                </span>
                <div>
                  <p className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#C65E3D] uppercase">
                    Demo Connector
                  </p>
                  <h2
                    id="add-repo-title"
                    className="font-[var(--font-serif)] text-2xl text-[#191A17]"
                  >
                    Add Repository (Demo)
                  </h2>
                </div>
              </div>

              <button
                type="button"
                onClick={onClose}
                aria-label="Close modal"
                className="cursor-pointer border border-[#D8D4C8] p-1.5 text-[#77766F] transition-colors hover:border-[#191A17] hover:text-[#191A17]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div>
                <label
                  htmlFor="repo-url-input"
                  className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase"
                >
                  Repository URL
                </label>
                <input
                  id="repo-url-input"
                  type="url"
                  value={repoUrl}
                  onChange={(e) => {
                    setRepoUrl(e.target.value);
                    if (error) setError(null);
                  }}
                  placeholder="https://github.com/acme-core/ledger-worker"
                  className="mt-1.5 w-full rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-code)] text-[12.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="repo-name-input"
                  className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase"
                >
                  Repository Name <span className="text-[#77766F]">(Optional)</span>
                </label>
                <input
                  id="repo-name-input"
                  type="text"
                  value={repoName}
                  onChange={(e) => setRepoName(e.target.value)}
                  placeholder="ledger-worker"
                  className="mt-1.5 w-full rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-code)] text-[12.5px] text-[#191A17] placeholder:text-[#77766F] focus:border-[#C65E3D] focus:outline-none"
                />
              </div>

              {error && (
                <p
                  role="alert"
                  className="border border-[#D95749]/40 bg-[#D95749]/10 px-3 py-2 text-[12.5px] text-[#D95749]"
                >
                  {error}
                </p>
              )}

              <div className="border border-[#D8D4C8] bg-[#EAE7DC]/60 px-3.5 py-2.5 text-[12px] leading-relaxed text-[#77766F]">
                <strong className="font-medium text-[#191A17]">
                  Frontend Demo Notice:
                </strong>{' '}
                Connecting adds a simulated local workspace entry only. No
                GitHub OAuth, cloning, or external API call is executed.
              </div>

              <div className="flex flex-col-reverse gap-3 pt-2 sm:flex-row sm:justify-end">
                <EditorialButton variant="secondary" size="sm" onClick={onClose}>
                  Cancel
                </EditorialButton>
                <EditorialButton type="submit" variant="primary" size="sm">
                  Connect (Demo)
                </EditorialButton>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
