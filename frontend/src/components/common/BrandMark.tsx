import type { SVGProps } from 'react';

interface BrandMarkProps {
  compact?: boolean;
  inverted?: boolean;
  className?: string;
}

export function BracketLogo({
  className = 'h-7 w-7',
  ...props
}: SVGProps<SVGSVGElement>) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={className}
      {...props}
    >
      <rect
        x="0.5"
        y="0.5"
        width="31"
        height="31"
        rx="2"
        className="fill-[#1B1C19] stroke-[#31322C]"
      />
      <path
        d="M12.25 9.5L7.25 16L12.25 22.5"
        stroke="#F3F1E8"
        strokeWidth="1.75"
        strokeLinecap="square"
      />
      <path
        d="M19.75 9.5L24.75 16L19.75 22.5"
        stroke="#F3F1E8"
        strokeWidth="1.75"
        strokeLinecap="square"
      />
      <path
        d="M17.5 8.5L14.5 23.5"
        stroke="#C65E3D"
        strokeWidth="1.85"
        strokeLinecap="square"
      />
    </svg>
  );
}

export function BrandMark({
  compact = false,
  inverted = false,
  className = '',
}: BrandMarkProps) {
  return (
    <span className={`inline-flex items-center gap-3 select-none ${className}`}>
      <BracketLogo className="h-7 w-7 shrink-0" />
      <span className="flex flex-col leading-none">
        <span
          className={`font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.18em] uppercase ${
            inverted ? 'text-[#F3F1E8]' : 'text-[#191A17]'
          }`}
        >
          CodeChange
        </span>
        {!compact && (
          <span
            className={`mt-0.5 font-[var(--font-mono-label)] text-[9.5px] tracking-[0.24em] uppercase ${
              inverted ? 'text-[#A8A69E]' : 'text-[#77766F]'
            }`}
          >
            Intelligence
          </span>
        )}
      </span>
    </span>
  );
}
