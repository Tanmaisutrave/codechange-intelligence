import { FEATURE_ITEMS, type FeatureItemData } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';
import { FeatureVisual } from './FeatureVisual';

const SURFACE_CLASSES: Record<FeatureItemData['surface'], string> = {
  dark: 'border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]',
  ivory: 'border-[#D8D4C8] bg-[#F3F1E8] text-[#191A17]',
  'ivory-deep': 'border-[#D8D4C8] bg-[#EAE7DC]/65 text-[#191A17]',
};

const SPAN_CLASSES = [
  'lg:col-span-7',
  'lg:col-span-5',
  'lg:col-span-5',
  'lg:col-span-7',
  'lg:col-span-6',
  'lg:col-span-6',
];

export function FeatureSection() {
  return (
    <section
      id="features"
      className="scroll-mt-16 border-b border-[#D8D4C8] bg-[#EAE7DC]/45 py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-6 pb-12 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="03" label="Platform Capabilities" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.4vw,3.85rem)] leading-[1.02] tracking-[-0.015em] text-[#191A17]">
              Intelligence{' '}
              <span className="italic text-[#C65E3D]">beyond the diff.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[16px] leading-[1.68] text-[#77766F]">
              Six interconnected analytical lenses designed to help developers,
              reviewers, and engineering leads focus verification where it counts.
            </p>
          </MotionReveal>
        </div>

        {/* Asymmetric 12-Column Editorial Feature Grid */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {FEATURE_ITEMS.map((feature, index) => {
            const isDark = feature.surface === 'dark';
            return (
              <MotionReveal
                key={feature.number}
                delay={(index % 2) * 0.08}
                className={`${SPAN_CLASSES[index]} flex flex-col justify-between border p-6 sm:p-8 ${SURFACE_CLASSES[feature.surface]}`}
              >
                <div>
                  <div
                    className={`flex items-center justify-between border-b pb-4 ${
                      isDark ? 'border-[#31322C]' : 'border-[#D8D4C8]'
                    }`}
                  >
                    <span className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.16em] text-[#C65E3D] uppercase">
                      FEATURE {feature.number}
                    </span>
                    <span
                      className={`font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] uppercase ${
                        isDark ? 'text-[#77766F]' : 'text-[#77766F]'
                      }`}
                    >
                      {isDark ? 'Dark Telemetry' : 'Diagnostic View'}
                    </span>
                  </div>

                  <h3
                    className={`mt-5 font-[var(--font-serif)] text-[28px] leading-[1.12] tracking-[-0.01em] sm:text-[32px] ${
                      isDark ? 'text-[#F3F1E8]' : 'text-[#191A17]'
                    }`}
                  >
                    {feature.title.charAt(0) + feature.title.slice(1).toLowerCase()}
                  </h3>

                  <p
                    className={`mt-2.5 text-[15px] font-medium ${
                      isDark ? 'text-[#D8D4C8]' : 'text-[#191A17]'
                    }`}
                  >
                    {feature.summary}
                  </p>

                  <p
                    className={`mt-2 text-[14px] leading-relaxed ${
                      isDark ? 'text-[#A8A69E]' : 'text-[#77766F]'
                    }`}
                  >
                    {feature.detail}
                  </p>
                </div>

                <div className="mt-6">
                  <FeatureVisual visualId={feature.visualId} />
                </div>
              </MotionReveal>
            );
          })}
        </div>
      </div>
    </section>
  );
}
