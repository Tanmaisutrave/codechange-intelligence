import { motion, useReducedMotion } from 'framer-motion';
import { FEATURE_TIMELINE_COMMITS } from '../../data/marketingData';

export function CommitTimeline() {
  const prefersReducedMotion = useReducedMotion();

  return (
    <div className="w-full border border-[#D8D4C8] bg-[#F3F1E8] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] pb-2.5">
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
          45-Day Bug-Fix Correlation
        </span>
        <div className="flex items-center gap-3 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 bg-[#D95749]" /> Bug fix
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 bg-[#72947B]" /> Feature/Chore
          </span>
        </div>
      </div>

      <div className="space-y-2.5">
        {FEATURE_TIMELINE_COMMITS.map((item, idx) => {
          const barColor = item.current
            ? '#C65E3D'
            : item.bugFix
              ? '#D95749'
              : '#72947B';

          return (
            <div key={item.hash} className="grid grid-cols-12 items-center gap-2">
              <span className="col-span-3 font-[var(--font-mono-code)] text-[10.5px] text-[#191A17]">
                {item.hash}
              </span>
              <div className="col-span-5">
                <div className="h-2 w-full bg-[#EAE7DC]">
                  <motion.div
                    initial={prefersReducedMotion ? false : { width: 0 }}
                    whileInView={{ width: `${item.churn}%` }}
                    viewport={{ once: true, amount: 0.2 }}
                    transition={{ duration: 0.45, delay: idx * 0.05 }}
                    className="h-full"
                    style={{ backgroundColor: barColor }}
                  />
                </div>
              </div>
              <span className="col-span-4 truncate text-right font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                {item.current ? 'Current diff' : item.bugFix ? 'Prior fix' : 'Nominal'}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
