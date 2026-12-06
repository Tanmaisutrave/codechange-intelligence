import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, GitBranch, LayoutDashboard, ShieldAlert, Terminal, X } from 'lucide-react';
import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { EditorialButton } from './EditorialButton';

export type ModalIntent = 'analyze' | 'demo' | 'signin' | 'get-started' | null;

interface PreviewModalProps {
  intent: ModalIntent;
  onClose: () => void;
  onInspectHeroPreview: () => void;
}

const MODAL_COPY: Record<
  Exclude<ModalIntent, null>,
  {
    eyebrow: string;
    title: string;
    subtitle: string;
    badge: string;
    primaryAction: string;
  }
> = {
  analyze: {
    eyebrow: 'PHASE 1 · INTERACTIVE PREVIEW',
    title: 'Repository Risk Briefing',
    subtitle:
      'Live GitHub OAuth and ML scoring pipelines are slated for Phase 2. Today, you can inspect our illustrative forensic telemetry for acme-core/payments-engine directly in the workspace preview.',
    badge: 'No live repository connection active yet',
    primaryAction: 'Inspect Live Sample Commit',
  },
  demo: {
    eyebrow: 'WALKTHROUGH · EXPLAINABLE ML',
    title: 'How CodeChange Evaluates a Diff',
    subtitle:
      'Follow the three-stage diagnostic pipeline from raw commit metadata to TreeSHAP feature attributions and downstream dependency risk.',
    badge: 'Interactive architecture walkthrough',
    primaryAction: 'Jump to Interactive Preview',
  },
  signin: {
    eyebrow: 'WORKSPACE ACCESS · PHASE 1',
    title: 'Authentication Preview',
    subtitle:
      'Team SSO and GitHub App authentication are not yet connected in this Phase 1 frontend foundation. Explore the interactive landing preview or review the scoring methodology.',
    badge: 'Authentication scheduled for Phase 2',
    primaryAction: 'Explore Interactive Preview',
  },
  'get-started': {
    eyebrow: 'EARLY ARCHITECTURE · PHASE 1',
    title: 'Begin With the Forensic Preview',
    subtitle:
      'CodeChange Intelligence is currently in Phase 1 (Design Foundation & Landing Experience). Review our illustrative risk report and SHAP methodology below.',
    badge: 'Design & UI Foundation Active',
    primaryAction: 'Inspect Sample Analysis',
  },
};

export function PreviewModal({
  intent,
  onClose,
  onInspectHeroPreview,
}: PreviewModalProps) {
  const prefersReducedMotion = useReducedMotion();
  const navigate = useNavigate();

  useEffect(() => {
    if (!intent) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [intent, onClose]);

  const copy = intent ? MODAL_COPY[intent] : null;

  return (
    <AnimatePresence>
      {intent && copy && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
          role="dialog"
          aria-modal="true"
          aria-labelledby="preview-modal-title"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: prefersReducedMotion ? 0 : 0.2 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#191A17]/55 backdrop-blur-[2px]"
          />

          <motion.div
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: prefersReducedMotion ? 0.1 : 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="relative z-10 w-full max-w-xl border border-[#D8D4C8] bg-[#F3F1E8] p-6 sm:p-8"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#D8D4C8] pb-4">
              <div>
                <p className="font-[var(--font-mono-label)] text-[11px] tracking-[0.18em] text-[#C65E3D] uppercase">
                  {copy.eyebrow}
                </p>
                <h3
                  id="preview-modal-title"
                  className="mt-1.5 font-[var(--font-serif)] text-3xl leading-tight text-[#191A17]"
                >
                  {copy.title}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close dialog"
                className="cursor-pointer border border-[#D8D4C8] p-1.5 text-[#77766F] transition-colors hover:border-[#191A17] hover:text-[#191A17]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="mt-5 text-[15px] leading-relaxed text-[#77766F]">
              {copy.subtitle}
            </p>

            <div className="mt-5 border border-[#D8D4C8] bg-[#EAE7DC]/70 p-4">
              <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-2.5">
                <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase">
                  Pipeline Scope
                </span>
                <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#C65E3D]">
                  {copy.badge}
                </span>
              </div>
              <ul className="mt-3 space-y-2.5 text-[13px] text-[#191A17]">
                <li className="flex items-start gap-2.5">
                  <GitBranch className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
                  <span>
                    <strong className="font-medium">Commit &amp; Churn Extraction:</strong>{' '}
                    Tracks 30-day file volatility, diff entropy, and author familiarity.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <Terminal className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
                  <span>
                    <strong className="font-medium">SHAP Risk Attribution:</strong>{' '}
                    Decomposes defect probability into inspectable per-metric contributions.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C65E3D]" />
                  <span>
                    <strong className="font-medium">Dependency Blast Radius:</strong>{' '}
                    Maps downstream modules affected by the proposed code change.
                  </span>
                </li>
              </ul>
            </div>

            <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
              <EditorialButton
                variant="secondary"
                size="sm"
                onClick={() => {
                  onClose();
                  navigate('/app');
                }}
              >
                <LayoutDashboard className="h-3.5 w-3.5 text-[#C65E3D]" />
                <span>Open Demo Workspace</span>
              </EditorialButton>

              <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center">
                <EditorialButton variant="ghost" size="sm" onClick={onClose}>
                  Close
                </EditorialButton>
                <EditorialButton
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    onClose();
                    onInspectHeroPreview();
                  }}
                >
                  {copy.primaryAction}
                  <ArrowRight className="h-3.5 w-3.5" />
                </EditorialButton>
              </div>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
