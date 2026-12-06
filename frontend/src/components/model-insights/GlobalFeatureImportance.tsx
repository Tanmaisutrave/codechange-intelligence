import { motion, useReducedMotion } from 'framer-motion';
import { GLOBAL_FEATURE_IMPORTANCE } from '../../data/modelInsightsData';

export function GlobalFeatureImportance() {
  const prefersReducedMotion = useReducedMotion();
  const maxImportance = GLOBAL_FEATURE_IMPORTANCE[0]?.importance ?? 0.25;

  return (
    <section
      aria-label="Global feature importance"
      className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-4">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Global Feature Importance
          </span>
          <h3 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Signals Driving Defect Risk Across Repositories
          </h3>
        </div>
        <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F] uppercase">
          Illustrative Normalized Weights
        </span>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
        {GLOBAL_FEATURE_IMPORTANCE.map((item, idx) => {
          const widthPct = Math.round((item.importance / maxImportance) * 100);
          return (
            <div
              key={item.feature}
              className="border border-[#D8D4C8] bg-[#EAE7DC]/40 p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
                    #{item.rank}
                  </span>
                  <span className="text-[14px] font-medium text-[#191A17]">
                    {item.feature}
                  </span>
                </div>
                <span className="font-[var(--font-mono-label)] text-[12px] font-medium text-[#191A17]">
                  {(item.importance * 100).toFixed(0)}%
                </span>
              </div>

              <div className="mt-2.5 h-1.5 w-full bg-[#D8D4C8]">
                <motion.div
                  initial={prefersReducedMotion ? false : { width: 0 }}
                  whileInView={{ width: `${widthPct}%` }}
                  viewport={{ once: true, amount: 0.2 }}
                  transition={{ duration: 0.45, delay: idx * 0.04 }}
                  className="h-full bg-[#C65E3D]"
                />
              </div>

              <p className="mt-2 text-[12.5px] leading-relaxed text-[#77766F]">
                {item.explanation}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
