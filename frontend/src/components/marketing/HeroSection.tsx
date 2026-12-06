import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, Play } from 'lucide-react';
import { EditorialButton } from '../common/EditorialButton';
import type { ModalIntent } from '../common/PreviewModal';
import { ForensicDashboardPreview } from './ForensicDashboardPreview';

interface HeroSectionProps {
  onOpenModal: (intent: ModalIntent) => void;
}

export function HeroSection({ onOpenModal }: HeroSectionProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <section
      id="top"
      className="relative border-b border-[#D8D4C8] bg-[#F3F1E8]"
    >
      <div className="mx-auto max-w-[1280px] px-5 pt-12 pb-16 sm:px-8 sm:pt-16 sm:pb-20 lg:px-10 lg:pt-20 lg:pb-24">
        <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-10 xl:gap-14">
          {/* Left Editorial Column */}
          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
            className="lg:col-span-5"
          >
            <div className="inline-flex items-center gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/70 px-3 py-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]" aria-hidden="true" />
              <span className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.2em] text-[#191A17] uppercase">
                Predict · Explain · Prevent
              </span>
            </div>

            <h1 className="mt-7 font-[var(--font-serif)] text-[clamp(2.85rem,5.4vw,4.75rem)] leading-[0.98] tracking-[-0.02em] text-[#191A17]">
              See the risk
              <br />
              behind every
              <br />
              <span className="italic text-[#C65E3D]">code change.</span>
            </h1>

            <p className="mt-6 max-w-[34rem] text-[16px] leading-[1.68] text-[#77766F] sm:text-[17px]">
              An intelligent machine learning platform that predicts software defect
              risks before deployment. Understand your changes, identify vulnerable
              areas, and build with confidence.
            </p>

            <div className="mt-9 flex flex-col gap-3 sm:flex-row sm:items-center">
              <EditorialButton
                variant="primary"
                size="lg"
                onClick={() => onOpenModal('analyze')}
              >
                <span>Analyze Repository</span>
                <ArrowRight className="h-4 w-4" />
              </EditorialButton>

              <EditorialButton
                variant="secondary"
                size="lg"
                onClick={() => onOpenModal('demo')}
              >
                <Play className="h-3.5 w-3.5 fill-current" />
                <span>Watch Demo</span>
              </EditorialButton>
            </div>

            {/* Technical annotation footer below hero CTAs */}
            <div className="mt-10 grid grid-cols-3 gap-4 border-t border-[#D8D4C8] pt-5">
              <div>
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Signals
                </span>
                <span className="mt-1 block text-[13px] font-medium text-[#191A17]">
                  Git &amp; Complexity
                </span>
              </div>
              <div>
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Explainability
                </span>
                <span className="mt-1 block text-[13px] font-medium text-[#191A17]">
                  SHAP Attributions
                </span>
              </div>
              <div>
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Output
                </span>
                <span className="mt-1 block text-[13px] font-medium text-[#191A17]">
                  Test Focus Briefs
                </span>
              </div>
            </div>
          </motion.div>

          {/* Right Forensic Product Composition */}
          <div className="lg:col-span-7">
            <ForensicDashboardPreview />
          </div>
        </div>
      </div>
    </section>
  );
}
