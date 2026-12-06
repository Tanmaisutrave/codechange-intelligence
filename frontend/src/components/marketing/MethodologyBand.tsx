import { METHODOLOGY_PILLARS } from '../../data/landingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';

export function MethodologyBand() {
  return (
    <section
      id="methodology"
      className="border-b border-[#D8D4C8] bg-[#1B1C19] py-20 text-[#F3F1E8] sm:py-24"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-8 border-b border-[#31322C] pb-10 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="03" label="Explainable Methodology" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.2rem,4vw,3.4rem)] leading-[1.04] tracking-[-0.015em] text-[#F3F1E8]">
              Black-box scores don&apos;t help code reviewers.{' '}
              <span className="italic text-[#C65E3D]">Evidence does.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[15px] leading-[1.68] text-[#A8A69E]">
              Every prediction is grounded in interpretable software metrics,
              SHAP feature attributions, and module dependency topology so teams
              know exactly what to verify before merge.
            </p>
          </MotionReveal>
        </div>

        <div className="mt-10 grid grid-cols-1 divide-y divide-[#31322C] border border-[#31322C] lg:grid-cols-3 lg:divide-x lg:divide-y-0">
          {METHODOLOGY_PILLARS.map((pillar, idx) => (
            <MotionReveal
              key={pillar.code}
              delay={idx * 0.08}
              className="flex flex-col justify-between bg-[#1B1C19] p-7 sm:p-8"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.18em] text-[#C65E3D]">
                    {pillar.code}
                  </span>
                  <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                    Verified Signal
                  </span>
                </div>

                <h3 className="mt-4 font-[var(--font-serif)] text-[28px] leading-tight text-[#F3F1E8]">
                  {pillar.title}
                </h3>
                <p className="mt-1 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
                  {pillar.subtitle}
                </p>
                <p className="mt-4 text-[14.5px] leading-[1.68] text-[#A8A69E]">
                  {pillar.description}
                </p>
              </div>

              <ul className="mt-7 space-y-2 border-t border-[#31322C] pt-4">
                {pillar.signals.map((sig) => (
                  <li
                    key={sig}
                    className="flex items-center gap-2.5 font-[var(--font-mono-label)] text-[11px] text-[#D8D4C8]"
                  >
                    <span className="h-1 w-1 bg-[#C65E3D]" aria-hidden="true" />
                    <span>{sig}</span>
                  </li>
                ))}
              </ul>
            </MotionReveal>
          ))}
        </div>
      </div>
    </section>
  );
}
