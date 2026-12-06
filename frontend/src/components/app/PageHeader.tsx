import type { ReactNode } from 'react';
import { SectionMarker } from '../common/SectionMarker';

interface PageHeaderProps {
  index: string;
  label: string;
  title: string;
  description: string;
  badge?: ReactNode;
}

export function PageHeader({
  index,
  label,
  title,
  description,
  badge,
}: PageHeaderProps) {
  return (
    <div className="flex flex-col justify-between gap-5 border-b border-[#D8D4C8] pb-7 sm:flex-row sm:items-end">
      <div>
        <SectionMarker index={index} label={label} />
        <h1 className="mt-4 font-[var(--font-serif)] text-[clamp(2.1rem,4vw,3.1rem)] leading-[1.04] tracking-[-0.015em] text-[#191A17]">
          {title}
        </h1>
        <p className="mt-3 max-w-2xl text-[15px] leading-[1.68] text-[#77766F]">
          {description}
        </p>
      </div>

      {badge && <div className="shrink-0">{badge}</div>}
    </div>
  );
}
