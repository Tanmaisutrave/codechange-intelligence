import { Info } from 'lucide-react';

interface DemoDataNoticeProps {
  lastRefreshedLabel?: string;
}

export function DemoDataNotice({
  lastRefreshedLabel = 'Simulated baseline',
}: DemoDataNoticeProps) {
  return (
    <div
      role="status"
      className="flex flex-col justify-between gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/65 px-4 py-2.5 sm:flex-row sm:items-center"
    >
      <div className="flex items-start gap-2.5 sm:items-center">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C65E3D] sm:mt-0" />
        <p className="text-[12.5px] leading-snug text-[#191A17]">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#C65E3D] uppercase">
            Illustrative Demo Data
          </span>
          <span className="mx-2 text-[#77766F]">·</span>
          <span className="text-[#77766F]">
            All risk scores, file rankings, and trend lines shown here are
            simulated workspace fixtures, not live ML predictions.
          </span>
        </p>
      </div>

      <span className="shrink-0 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
        {lastRefreshedLabel}
      </span>
    </div>
  );
}
