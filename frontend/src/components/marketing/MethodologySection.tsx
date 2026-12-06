import { METHODOLOGY_PILLARS_P2 } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';
import { MlPipeline } from '../visualizations/MlPipeline';

export function MethodologySection() {
  return (
    <section
      id="methodology"
      className="scroll-mt-16 border-b border-[#31322C] bg-[#1B1C19] py-20 text-[#F3F1E8] sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-8 border-b border-[#31322C] pb-12 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="04" label="Methodology" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.3vw,3.75rem)] leading-[1.03] tracking-[-0.015em] text-[#F3F1E8]">
              Built on evidence.{' '}
              <span className="italic text-[#C65E3D]">
                Explained by intelligence.
              </span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[15.5px] leading-[1.7] text-[#A8A69E]">
              Our planned analytical architecture combines repository change
              metrics, historical defect signals, tree-based classification, and
              SHAP explainability. These components define the Phase 2 blueprint;
              models are not yet trained or operational.
            </p>
          </MotionReveal>
        </div>

        {/* Four Methodology Pillars */}
        <div className="mt-10 grid grid-cols-1 divide-y divide-[#31322C] border border-[#31322C] md:grid-cols-2 md:divide-x lg:grid-cols-4 lg:divide-y-0">
          {METHODOLOGY_PILLARS_P2.map((pillar, idx) => (
            <MotionReveal
              key={pillar.number}
              delay={idx * 0.06}
              className="flex flex-col justify-between bg-[#1B1C19] p-6 sm:p-7"
            >
              <div>
                <div className="flex items-center justify-between border-b border-[#31322C] pb-4">
                  <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.18em] text-[#C65E3D]">
                    {pillar.number} — PILLAR
                  </span>
                  <span className="font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em] text-[#77766F] uppercase">
                    Planned
                  </span>
                </div>

                <h3 className="mt-5 font-[var(--font-serif)] text-[26px] leading-tight text-[#F3F1E8]">
                  {pillar.title.charAt(0) + pillar.title.slice(1).toLowerCase()}
                </h3>

                <p className="mt-2.5 text-[14px] leading-relaxed text-[#A8A69E]">
                  {pillar.summary}
                </p>
              </div>

              <ul className="mt-6 space-y-2 border-t border-[#31322C] pt-4">
                {pillar.items.map((item) => (
                  <li
                    key={item}
                    className="flex items-center gap-2.5 font-[var(--font-mono-label)] text-[11px] text-[#D8D4C8]"
                  >
                    <span className="h-1 w-1 shrink-0 bg-[#C65E3D]" aria-hidden="true" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </MotionReveal>
          ))}
        </div>

        {/* Interactive 6-Stage ML Pipeline */}
        <MotionReveal delay={0.12} className="mt-10">
          <MlPipeline />
        </MotionReveal>
      </div>
    </section>
  );
}
