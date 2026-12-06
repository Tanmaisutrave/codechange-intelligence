import { ABOUT_PILLARS } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';

export function AboutSection() {
  return (
    <section
      id="about"
      className="relative scroll-mt-16 overflow-hidden border-b border-[#D8D4C8] bg-[#EAE7DC]/55 py-20 sm:py-24 lg:py-28"
    >
      {/* Subtle Technical Background Illustration */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1200 520"
        className="pointer-events-none absolute inset-0 h-full w-full opacity-35"
        preserveAspectRatio="xMidYMid slice"
      >
        <defs>
          <pattern
            id="about-blueprint-grid"
            width="48"
            height="48"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 48 0 L 0 0 0 48"
              fill="none"
              stroke="#D8D4C8"
              strokeWidth="0.75"
            />
          </pattern>
        </defs>
        <rect width="1200" height="520" fill="url(#about-blueprint-grid)" />
        <circle
          cx="1040"
          cy="140"
          r="190"
          fill="none"
          stroke="#C65E3D"
          strokeOpacity="0.22"
          strokeWidth="1"
          strokeDasharray="4 6"
        />
        <circle
          cx="1040"
          cy="140"
          r="115"
          fill="none"
          stroke="#77766F"
          strokeOpacity="0.22"
          strokeWidth="1"
        />
        <line
          x1="800"
          y1="140"
          x2="1200"
          y2="140"
          stroke="#D8D4C8"
          strokeWidth="1"
        />
        <line
          x1="1040"
          y1="0"
          x2="1040"
          y2="400"
          stroke="#D8D4C8"
          strokeWidth="1"
        />
      </svg>

      <div className="relative z-10 mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-12 lg:grid-cols-12 lg:gap-14">
          {/* Left Editorial Overview */}
          <MotionReveal className="lg:col-span-5">
            <SectionMarker index="06" label="About The Project" />

            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.3vw,3.75rem)] leading-[1.03] tracking-[-0.015em] text-[#191A17]">
              Software quality starts{' '}
              <span className="italic text-[#C65E3D]">before deployment.</span>
            </h2>

            <p className="mt-6 text-[16px] leading-[1.72] text-[#77766F]">
              CodeChange Intelligence explores the relationship between software
              changes and defect patterns. By combining repository analytics,
              machine learning, and explainable AI, the platform aims to help
              developers make more informed testing and review decisions.
            </p>

            <div className="mt-8 border border-[#D8D4C8] bg-[#F3F1E8] p-5">
              <span className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
                Technology Project Scope
              </span>
              <p className="mt-2 text-[14px] leading-relaxed text-[#191A17]">
                Designed as an explainable decision-support workbench for
                software engineers, reviewers, and technical leads—pairing Git
                commit signals with transparent reasoning rather than opaque
                scores.
              </p>
            </div>
          </MotionReveal>

          {/* Right Four Pillars Grid */}
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:col-span-7">
            {ABOUT_PILLARS.map((pillar, idx) => (
              <MotionReveal
                key={pillar.index}
                delay={idx * 0.06}
                className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8]/95 p-6 sm:p-7"
              >
                <div>
                  <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
                    {pillar.index}
                  </span>
                  <h3 className="mt-3 font-[var(--font-serif)] text-[26px] leading-tight text-[#191A17]">
                    {pillar.title}
                  </h3>
                  <p className="mt-3 text-[14.5px] leading-[1.68] text-[#77766F]">
                    {pillar.description}
                  </p>
                </div>

                <div className="mt-6 h-[1px] w-10 bg-[#D8D4C8]" aria-hidden="true" />
              </MotionReveal>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
