import { SIGNAL_COMPARISON } from '../../data/landingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';

export function ProductIntroSection() {
  const severityStyles = {
    high: 'text-[#D95749] border-[#D95749]/40 bg-[#D95749]/8',
    warning: 'text-[#D99442] border-[#D99442]/40 bg-[#D99442]/8',
    safe: 'text-[#72947B] border-[#72947B]/40 bg-[#72947B]/10',
  };

  return (
    <section
      id="product"
      className="border-b border-[#D8D4C8] bg-[#EAE7DC]/55 py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-12 lg:grid-cols-12 lg:gap-14">
          {/* Left Editorial Statement */}
          <MotionReveal className="lg:col-span-5">
            <SectionMarker index="01" label="Diagnostic Thesis" />

            <h2 className="mt-6 font-[var(--font-serif)] text-[clamp(2.2rem,4vw,3.45rem)] leading-[1.04] tracking-[-0.015em] text-[#191A17]">
              Understand the change.
              <br />
              <span className="italic text-[#C65E3D]">Before</span> it becomes a
              problem.
            </h2>

            <p className="mt-6 max-w-md text-[16px] leading-[1.7] text-[#77766F]">
              Software defects rarely appear without warning. Historical changes,
              code complexity, and dependency patterns contain signals that help
              identify potential risks.
            </p>

            <div className="mt-8 border-l-2 border-[#C65E3D] pl-4">
              <p className="font-[var(--font-mono-label)] text-[11px] tracking-[0.06em] text-[#191A17]">
                WHY LINE COUNTS ARE NOT ENOUGH
              </p>
              <p className="mt-1.5 text-[14px] leading-relaxed text-[#77766F]">
                A 20-line patch in a high-churn, tightly coupled module carries
                far greater regression risk than a 200-line isolated refactor.
              </p>
            </div>
          </MotionReveal>

          {/* Right Understated Forensic Signal Ledger */}
          <MotionReveal delay={0.12} className="lg:col-span-7">
            <div className="border border-[#D8D4C8] bg-[#F3F1E8]">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] bg-[#EAE7DC]/75 px-5 py-3.5">
                <span className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.16em] text-[#191A17] uppercase">
                  Signal Extraction Ledger
                </span>
                <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#77766F] uppercase">
                  Surface Diff vs. Forensic Signal
                </span>
              </div>

              <div className="divide-y divide-[#D8D4C8]">
                {SIGNAL_COMPARISON.map((row) => (
                  <div
                    key={row.signal}
                    className="grid grid-cols-1 gap-3 px-5 py-4 sm:grid-cols-12 sm:items-center sm:gap-4"
                  >
                    <div className="sm:col-span-4">
                      <p className="text-[14px] font-medium text-[#191A17]">
                        {row.signal}
                      </p>
                      <p className="mt-0.5 font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                        Diff view: {row.surfaceView}
                      </p>
                    </div>

                    <div className="sm:col-span-6">
                      <p className="text-[13.5px] leading-snug text-[#191A17]">
                        {row.forensicSignal}
                      </p>
                    </div>

                    <div className="flex sm:col-span-2 sm:justify-end">
                      <span
                        className={`inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[10.5px] font-medium ${severityStyles[row.severity]}`}
                      >
                        {row.weight}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </MotionReveal>
        </div>
      </div>
    </section>
  );
}
