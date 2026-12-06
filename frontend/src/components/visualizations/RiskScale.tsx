import { motion, useReducedMotion } from 'framer-motion';

interface RiskScaleProps {
  score: number;
  label?: string;
  compact?: boolean;
  dark?: boolean;
}

export function RiskScale({
  score,
  label = 'Illustrative Score',
  compact = false,
  dark = false,
}: RiskScaleProps) {
  const prefersReducedMotion = useReducedMotion();
  const clamped = Math.max(0, Math.min(100, score));

  const tier =
    clamped >= 70
      ? { name: 'HIGH', color: '#D95749' }
      : clamped >= 40
        ? { name: 'MEDIUM', color: '#D99442' }
        : { name: 'LOW', color: '#72947B' };

  return (
    <div className="w-full">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <span
          className={`font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] uppercase ${
            dark ? 'text-[#A8A69E]' : 'text-[#77766F]'
          }`}
        >
          {label}
        </span>
        <div className="flex items-center gap-2">
          <span
            className="font-[var(--font-mono-label)] text-[11px] font-medium"
            style={{ color: tier.color }}
          >
            {clamped}/100 · {tier.name}
          </span>
        </div>
      </div>

      <div className="relative pt-4 pb-6">
        {/* Animated Marker */}
        <motion.div
          initial={prefersReducedMotion ? { left: `${clamped}%` } : { left: '0%' }}
          whileInView={{ left: `${clamped}%` }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: prefersReducedMotion ? 0 : 0.75, ease: [0.22, 1, 0.36, 1] }}
          className="absolute top-0 -translate-x-1/2"
        >
          <div className="flex flex-col items-center">
            <span
              className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] font-medium"
              style={{
                backgroundColor: dark ? '#1B1C19' : '#F3F1E8',
                borderColor: tier.color,
                color: tier.color,
              }}
            >
              {clamped}
            </span>
            <span
              className="h-2.5 w-[1.5px]"
              style={{ backgroundColor: tier.color }}
              aria-hidden="true"
            />
          </div>
        </motion.div>

        {/* Three-segment Risk Track */}
        <div
          className={`flex w-full overflow-hidden border ${
            compact ? 'h-2.5' : 'h-3.5'
          } ${dark ? 'border-[#31322C] bg-[#141512]' : 'border-[#D8D4C8] bg-[#EAE7DC]'}`}
          role="img"
          aria-label={`Risk scale showing ${clamped} out of 100 (${tier.name} risk)`}
        >
          <div className="h-full w-[40%] bg-[#72947B]/85" title="Low Risk: 0–39" />
          <div
            className={`h-full w-[30%] border-x bg-[#D99442]/85 ${
              dark ? 'border-[#1B1C19]' : 'border-[#F3F1E8]'
            }`}
            title="Medium Risk: 40–69"
          />
          <div className="h-full w-[30%] bg-[#D95749]/85" title="High Risk: 70–100" />
        </div>

        {/* Scale Ticks */}
        <div
          className={`mt-2 flex items-center justify-between font-[var(--font-mono-label)] text-[9.5px] ${
            dark ? 'text-[#77766F]' : 'text-[#77766F]'
          }`}
        >
          <span>0 · LOW</span>
          <span>40 · MEDIUM</span>
          <span>70 · HIGH</span>
          <span>100</span>
        </div>
      </div>
    </div>
  );
}
