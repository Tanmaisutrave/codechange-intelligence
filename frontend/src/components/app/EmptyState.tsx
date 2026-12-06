import type { LucideIcon } from 'lucide-react';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';

interface EmptyStateProps {
  icon: LucideIcon;
  eyebrow: string;
  title: string;
  description: string;
  statusLabel?: string;
  plannedCapabilities: string[];
  repositoryLabel?: string;
}

export function EmptyState({
  icon: Icon,
  eyebrow,
  title,
  description,
  statusLabel = 'Coming in the next phase',
  plannedCapabilities,
  repositoryLabel,
}: EmptyStateProps) {
  return (
    <div className="forensic-grid-bg border border-[#D8D4C8] bg-[#F3F1E8] p-6 sm:p-10">
      <div className="mx-auto max-w-3xl border border-[#D8D4C8] bg-[#F3F1E8] p-6 sm:p-9">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D8D4C8] pb-5">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center border border-[#31322C] bg-[#1B1C19] text-[#C65E3D]">
              <Icon className="h-5 w-5" strokeWidth={1.75} />
            </span>
            <div>
              <span className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
                {eyebrow}
              </span>
              {repositoryLabel && (
                <span className="mt-0.5 block font-[var(--font-mono-code)] text-[11.5px] text-[#77766F]">
                  Active context: {repositoryLabel}
                </span>
              )}
            </div>
          </div>

          <span className="inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/80 px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
            <span className="h-1.5 w-1.5 rounded-full bg-[#D99442]" aria-hidden="true" />
            {statusLabel}
          </span>
        </div>

        <h2 className="mt-6 font-[var(--font-serif)] text-3xl leading-tight text-[#191A17]">
          {title}
        </h2>
        <p className="mt-3 text-[15px] leading-[1.7] text-[#77766F]">
          {description}
        </p>

        <div className="mt-6 border border-[#D8D4C8] bg-[#EAE7DC]/50 p-4 sm:p-5">
          <p className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
            Planned Surface Scope
          </p>
          <ul className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {plannedCapabilities.map((item) => (
              <li
                key={item}
                className="flex items-start gap-2 text-[13.5px] text-[#191A17]"
              >
                <span
                  className="mt-2 h-1 w-1 shrink-0 bg-[#C65E3D]"
                  aria-hidden="true"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-7 flex flex-wrap items-center justify-between gap-4 border-t border-[#D8D4C8] pt-5">
          <Link
            to="/app"
            className="inline-flex items-center gap-2 rounded-[2px] border border-[#191A17]/30 px-4 py-2 text-[13px] font-medium text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Overview</span>
          </Link>

          <Link
            to="/#methodology"
            className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] text-[#77766F] uppercase transition-colors hover:text-[#C65E3D]"
          >
            <span>View Methodology</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
