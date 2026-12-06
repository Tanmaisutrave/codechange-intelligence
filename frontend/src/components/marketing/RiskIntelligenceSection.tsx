import { FileCheck2, Info } from 'lucide-react';
import { useState } from 'react';
import { RISK_TIERS, SAMPLE_RISK_REPORT } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';
import { RiskScale } from '../visualizations/RiskScale';

export function RiskIntelligenceSection() {
  const [selectedTierId, setSelectedTierId] = useState<'low' | 'medium' | 'high'>('high');

  const activeTier =
    RISK_TIERS.find((tier) => tier.id === selectedTierId) ?? RISK_TIERS[2];

  const tierScore =
    selectedTierId === 'high' ? 78 : selectedTierId === 'medium' ? 54 : 22;

  return (
    <section
      id="risk-intelligence"
      className="scroll-mt-16 border-b border-[#D8D4C8] bg-[#F3F1E8] py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-8 pb-12 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="05" label="Risk Intelligence" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.4vw,3.8rem)] leading-[1.03] tracking-[-0.015em] text-[#191A17]">
              Not every change carries{' '}
              <span className="italic text-[#C65E3D]">the same risk.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[16px] leading-[1.68] text-[#77766F]">
              Risk bands calibrate review depth and testing focus across every
              commit—from routine low-impact edits to complex, historically
              volatile changes.
            </p>
          </MotionReveal>
        </div>

        {/* Large Visual Risk Scale & Interactive Band Explorer */}
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <MotionReveal className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-6 sm:p-8 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-4">
              <span className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.16em] text-[#191A17] uppercase">
                Calibrated Defect Risk Scale (0–100)
              </span>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                Select tier to preview band
              </span>
            </div>

            <div className="mt-6">
              <RiskScale
                score={tierScore}
                label={`Active Tier Preview · ${activeTier.label}`}
              />
            </div>

            {/* Three Risk Categories */}
            <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
              {RISK_TIERS.map((tier) => {
                const isSelected = tier.id === selectedTierId;
                return (
                  <button
                    key={tier.id}
                    type="button"
                    onClick={() => setSelectedTierId(tier.id)}
                    aria-pressed={isSelected}
                    className={`cursor-pointer border p-4 text-left transition-colors ${
                      isSelected
                        ? 'border-[#191A17] bg-[#F3F1E8]'
                        : 'border-[#D8D4C8] bg-[#F3F1E8]/60 hover:border-[#77766F]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[11px] font-medium text-[#191A17]">
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: tier.color }}
                          aria-hidden="true"
                        />
                        {tier.label}
                      </span>
                    </div>
                    <p
                      className="mt-2 font-[var(--font-serif)] text-2xl leading-none"
                      style={{ color: tier.color }}
                    >
                      {tier.range}
                    </p>
                    <p className="mt-2.5 text-[12.5px] leading-relaxed text-[#77766F]">
                      {tier.summary}
                    </p>
                  </button>
                );
              })}
            </div>

            <div className="mt-5 border-t border-[#D8D4C8] pt-4">
              <p className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#77766F] uppercase">
                Recommended Engineering Posture · {activeTier.label}
              </p>
              <p className="mt-1.5 text-[14.5px] leading-relaxed text-[#191A17]">
                {activeTier.guidance}
              </p>
            </div>
          </MotionReveal>

          {/* Sample Illustrative Report */}
          <MotionReveal
            delay={0.1}
            className="flex flex-col justify-between border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8] sm:p-8 lg:col-span-5"
          >
            <div>
              <div className="flex items-center justify-between border-b border-[#31322C] pb-4">
                <div className="flex items-center gap-2">
                  <FileCheck2 className="h-4 w-4 text-[#C65E3D]" />
                  <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.16em] uppercase">
                    Sample Illustrative Report
                  </span>
                </div>
                <span className="border border-[#D95749]/45 bg-[#D95749]/12 px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#D95749]">
                  HIGH
                </span>
              </div>

              <dl className="mt-6 divide-y divide-[#31322C] font-[var(--font-mono-label)] text-[12.5px]">
                <div className="flex items-center justify-between py-3">
                  <dt className="text-[#A8A69E]">Commit</dt>
                  <dd className="font-[var(--font-mono-code)] text-[#F3F1E8]">
                    {SAMPLE_RISK_REPORT.commit}
                  </dd>
                </div>

                <div className="flex items-center justify-between py-3">
                  <dt className="text-[#A8A69E]">Risk Score</dt>
                  <dd className="font-[var(--font-serif)] text-3xl leading-none text-[#D95749]">
                    {SAMPLE_RISK_REPORT.riskScore}
                    <span className="font-[var(--font-mono-label)] text-[12px] text-[#77766F]">
                      /100
                    </span>
                  </dd>
                </div>

                <div className="flex items-center justify-between py-3">
                  <dt className="text-[#A8A69E]">Classification</dt>
                  <dd className="text-[#D95749]">
                    {SAMPLE_RISK_REPORT.classification}
                  </dd>
                </div>

                <div className="flex items-center justify-between py-3">
                  <dt className="text-[#A8A69E]">Files Analyzed</dt>
                  <dd className="text-[#F3F1E8]">
                    {SAMPLE_RISK_REPORT.filesAnalyzed}
                  </dd>
                </div>

                <div className="py-3.5">
                  <dt className="text-[#A8A69E]">Recommended Action</dt>
                  <dd className="mt-1.5 font-[var(--font-sans)] text-[14px] font-medium text-[#D99442]">
                    {SAMPLE_RISK_REPORT.recommendedAction}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="mt-6 flex items-start gap-2.5 border border-[#31322C] bg-[#141512] p-3.5">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#A8A69E]" />
              <p className="text-[12px] leading-relaxed text-[#A8A69E]">
                {SAMPLE_RISK_REPORT.disclaimer}
              </p>
            </div>
          </MotionReveal>
        </div>
      </div>
    </section>
  );
}
