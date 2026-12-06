import type { LucideIcon } from 'lucide-react';
import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';

interface QuickActionCardProps {
  to: string;
  index: string;
  title: string;
  description: string;
  ctaLabel: string;
  icon: LucideIcon;
}

export function QuickActionCard({
  to,
  index,
  title,
  description,
  ctaLabel,
  icon: Icon,
}: QuickActionCardProps) {
  return (
    <Link
      to={to}
      className="group flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5 transition-colors duration-150 hover:border-[#C65E3D] hover:bg-[#EAE7DC]/55"
    >
      <div>
        <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
          <span className="font-[var(--font-mono-label)] text-[11px] font-medium text-[#C65E3D]">
            {index}
          </span>
          <Icon
            className="h-4 w-4 text-[#77766F] transition-colors group-hover:text-[#C65E3D]"
            strokeWidth={1.75}
          />
        </div>
        <h3 className="mt-4 font-[var(--font-serif)] text-2xl leading-snug text-[#191A17]">
          {title}
        </h3>
        <p className="mt-2 text-[13.5px] leading-relaxed text-[#77766F]">
          {description}
        </p>
      </div>

      <div className="mt-5 flex items-center justify-between border-t border-[#D8D4C8] pt-3 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase">
        <span>{ctaLabel}</span>
        <ArrowRight className="h-3.5 w-3.5 text-[#77766F] transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-[#C65E3D]" />
      </div>
    </Link>
  );
}
