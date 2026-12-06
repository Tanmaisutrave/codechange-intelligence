import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight } from 'lucide-react';
import { useState } from 'react';
import { ML_PIPELINE_STAGES } from '../../data/marketingData';

export function MlPipeline() {
  const [selectedId, setSelectedId] = useState<string>('ml-prediction');
  const prefersReducedMotion = useReducedMotion();

  const activeStage =
    ML_PIPELINE_STAGES.find((stage) => stage.id === selectedId) ??
    ML_PIPELINE_STAGES[0];

  return (
    <div className="border border-[#31322C] bg-[#161714] p-5 sm:p-7 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] pb-4">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.18em] text-[#C65E3D] uppercase">
            Planned Scoring Pipeline Architecture
          </span>
          <p className="mt-1 text-[13px] text-[#A8A69E]">
            Select any stage to inspect planned data flow. Models are not yet trained or operational.
          </p>
        </div>
        <span className="border border-[#31322C] bg-[#232420] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D8D4C8] uppercase">
          6-Stage Design Blueprint
        </span>
      </div>

      {/* Horizontal Flow on Desktop, Vertical Clean Stack on Mobile */}
      <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        {ML_PIPELINE_STAGES.map((stage, index) => {
          const isActive = stage.id === selectedId;
          const isLast = index === ML_PIPELINE_STAGES.length - 1;

          return (
            <div key={stage.id} className="relative flex items-stretch gap-2">
              <button
                type="button"
                onClick={() => setSelectedId(stage.id)}
                aria-pressed={isActive}
                className={`group flex w-full cursor-pointer flex-col justify-between border p-4 text-left transition-colors duration-200 ${
                  isActive
                    ? 'border-[#C65E3D] bg-[#232420]'
                    : 'border-[#31322C] bg-[#1B1C19] hover:border-[#77766F]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] ${
                      isActive ? 'text-[#C65E3D]' : 'text-[#77766F]'
                    }`}
                  >
                    {stage.step}
                  </span>
                  {!prefersReducedMotion && isActive && (
                    <motion.span
                      layoutId="pipeline-active-dot"
                      className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]"
                    />
                  )}
                </div>

                <div className="mt-4">
                  <p className="font-[var(--font-serif)] text-xl leading-snug text-[#F3F1E8]">
                    {stage.label}
                  </p>
                  <p className="mt-1 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
                    {stage.sublabel}
                  </p>
                </div>
              </button>

              {!isLast && (
                <div
                  aria-hidden="true"
                  className="hidden items-center justify-center text-[#C65E3D]/70 lg:flex"
                >
                  <ArrowRight className="h-3.5 w-3.5 shrink-0" />
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Animated Progress Connector Line */}
      <div
        className="mt-4 hidden h-[1px] w-full overflow-hidden bg-[#2C2D28] lg:block"
        aria-hidden="true"
      >
        <motion.div
          initial={prefersReducedMotion ? false : { x: '-100%' }}
          whileInView={{ x: '0%' }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
          className="h-full w-full bg-gradient-to-r from-[#C65E3D]/20 via-[#C65E3D] to-[#72947B]/70"
        />
      </div>

      {/* Selected Stage Inspector */}
      <div className="mt-5 grid grid-cols-1 gap-4 border border-[#31322C] bg-[#1B1C19] p-4 sm:grid-cols-3 sm:p-5">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Stage {activeStage.step} · Inputs
          </span>
          <p className="mt-1.5 text-[13px] leading-relaxed text-[#F3F1E8]">
            {activeStage.inputs}
          </p>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
            Expected Output
          </span>
          <p className="mt-1.5 text-[13px] leading-relaxed text-[#F3F1E8]">
            {activeStage.outputs}
          </p>
        </div>

        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
            Engineering Note
          </span>
          <p className="mt-1.5 text-[13px] leading-relaxed text-[#A8A69E]">
            {activeStage.note}
          </p>
        </div>
      </div>
    </div>
  );
}
