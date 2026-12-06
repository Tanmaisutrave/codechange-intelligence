import { motion, useReducedMotion } from 'framer-motion';
import { Activity, FileSearch, GitBranch } from 'lucide-react';
import { THREE_STEPS } from '../../data/landingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';

const STEP_ICONS = [GitBranch, Activity, FileSearch];

export function ThreeStepOverview() {
  const prefersReducedMotion = useReducedMotion();

  return (
    <section
      id="how-it-works"
      className="border-b border-[#D8D4C8] bg-[#F3F1E8] py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div
          id="features"
          className="flex flex-col justify-between gap-6 border-b border-[#D8D4C8] pb-10 md:flex-row md:items-end"
        >
          <MotionReveal>
            <SectionMarker index="02" label="Workflow Architecture" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.3vw,3.7rem)] leading-[1.02] tracking-[-0.015em] text-[#191A17]">
              From code to <span className="italic text-[#C65E3D]">confidence.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="max-w-sm">
            <p className="text-[15px] leading-relaxed text-[#77766F]">
              Three focused stages turn raw repository history into clear,
              explainable testing priorities for reviewers and engineering leads.
            </p>
          </MotionReveal>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
          {THREE_STEPS.map((step, index) => {
            const Icon = STEP_ICONS[index];
            return (
              <motion.article
                key={step.number}
                initial={prefersReducedMotion ? false : { opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{
                  duration: 0.5,
                  delay: index * 0.09,
                  ease: [0.22, 1, 0.36, 1],
                }}
                whileHover={prefersReducedMotion ? undefined : { y: -3 }}
                className="group relative flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-7 transition-colors duration-200 hover:border-[#C65E3D] hover:bg-[#EAE7DC]/45 sm:p-8"
              >
                <div>
                  <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-5">
                    <span className="font-[var(--font-mono-label)] text-[12px] font-medium tracking-[0.18em] text-[#C65E3D]">
                      {step.number} — {step.title}
                    </span>
                    <span className="inline-flex h-9 w-9 items-center justify-center border border-[#D8D4C8] bg-[#EAE7DC]/60 text-[#191A17] transition-colors duration-200 group-hover:border-[#C65E3D] group-hover:text-[#C65E3D]">
                      <Icon className="h-4 w-4" strokeWidth={1.75} />
                    </span>
                  </div>

                  <p className="mt-6 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.15em] text-[#77766F] uppercase">
                    {step.annotation}
                  </p>

                  <h3 className="mt-2 font-[var(--font-serif)] text-3xl leading-tight text-[#191A17]">
                    {step.title.charAt(0) + step.title.slice(1).toLowerCase()}
                  </h3>

                  <p className="mt-4 text-[15px] leading-[1.68] text-[#77766F]">
                    {step.description}
                  </p>
                </div>

                <div className="mt-8 border-t border-[#D8D4C8] pt-4">
                  <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.06em] text-[#191A17]">
                    {step.metricLabel}
                  </span>
                </div>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
