import { motion, useReducedMotion } from 'framer-motion';
import type { ShapFeature } from '../../data/landingData';

interface ShapAttributionProps {
  features: ShapFeature[];
  dark?: boolean;
  title?: string;
}

export function ShapAttribution({
  features,
  dark = false,
  title = 'SHAP Feature Attribution',
}: ShapAttributionProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <div className="w-full">
      <div className="mb-3 flex items-center justify-between gap-2">
        <span
          className={`font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] uppercase ${
            dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
          }`}
        >
          {title}
        </span>
        <span className="font-[var(--font-mono-label)] text-[9.5px] text-[#C65E3D]">
          + Risk / − Buffer
        </span>
      </div>

      <div className="space-y-3">
        {features.map((item, idx) => {
          const isPositive = item.impact >= 0;
          const barWidth = Math.min(Math.abs(item.impact) * 230, 100);
          const barColor = isPositive ? '#C65E3D' : '#72947B';

          return (
            <div key={item.feature}>
              <div className="flex items-center justify-between gap-2 font-[var(--font-mono-label)] text-[10.5px]">
                <span
                  className={`truncate ${dark ? 'text-[#F3F1E8]' : 'text-[#191A17]'}`}
                >
                  {item.feature}
                </span>
                <span className="shrink-0 font-medium" style={{ color: barColor }}>
                  {isPositive ? `+${item.impact.toFixed(2)}` : item.impact.toFixed(2)}
                </span>
              </div>

              <div className="mt-1.5 flex items-center gap-2.5">
                {/* Diverging Bar Track */}
                <div
                  className={`relative grid h-2 flex-1 grid-cols-2 ${
                    dark ? 'bg-[#262722]' : 'bg-[#EAE7DC]'
                  }`}
                >
                  {/* Negative (Left half, right-aligned) */}
                  <div
                    className={`flex justify-end border-r ${
                      dark ? 'border-[#3D3E37]' : 'border-[#C8C3B4]'
                    }`}
                  >
                    {!isPositive && (
                      <motion.div
                        initial={prefersReducedMotion ? false : { width: 0 }}
                        whileInView={{ width: `${barWidth}%` }}
                        viewport={{ once: true, amount: 0.2 }}
                        transition={{
                          duration: 0.45,
                          delay: idx * 0.06,
                          ease: [0.22, 1, 0.36, 1],
                        }}
                        className="h-full bg-[#72947B]"
                      />
                    )}
                  </div>

                  {/* Positive (Right half, left-aligned) */}
                  <div className="flex justify-start">
                    {isPositive && (
                      <motion.div
                        initial={prefersReducedMotion ? false : { width: 0 }}
                        whileInView={{ width: `${barWidth}%` }}
                        viewport={{ once: true, amount: 0.2 }}
                        transition={{
                          duration: 0.45,
                          delay: idx * 0.06,
                          ease: [0.22, 1, 0.36, 1],
                        }}
                        className="h-full bg-[#C65E3D]"
                      />
                    )}
                  </div>
                </div>

                <span
                  className={`w-20 shrink-0 text-right font-[var(--font-mono-label)] text-[9.5px] ${
                    dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
                  }`}
                >
                  {item.value}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
