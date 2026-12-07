import { Activity, AlertTriangle } from 'lucide-react';

interface BackendStatusNoticeProps {
  connected: boolean;
  label: string;
  detail: string;
  rightBadge?: string;
}

export function BackendStatusNotice({
  connected,
  label,
  detail,
  rightBadge,
}: BackendStatusNoticeProps) {
  return (
    <div
      role="status"
      className={`flex flex-col justify-between gap-2 border px-4 py-2.5 sm:flex-row sm:items-center ${
        connected
          ? 'border-[#72947B]/45 bg-[#72947B]/10'
          : 'border-[#D95749]/45 bg-[#D95749]/10'
      }`}
    >
      <div className="flex items-start gap-2.5 sm:items-center">
        {connected ? (
          <Activity className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#72947B] sm:mt-0" />
        ) : (
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D95749] sm:mt-0" />
        )}
        <p className="text-[12.5px] leading-snug text-[#191A17]">
          <span
            className={`font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] uppercase ${
              connected ? 'text-[#4B6B54]' : 'text-[#D95749]'
            }`}
          >
            {label}
          </span>
          <span className="mx-2 text-[#77766F]">·</span>
          <span className="text-[#5C5B55]">{detail}</span>
        </p>
      </div>

      {rightBadge && (
        <span className="shrink-0 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
          {rightBadge}
        </span>
      )}
    </div>
  );
}
