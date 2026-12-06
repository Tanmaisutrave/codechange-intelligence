interface SectionMarkerProps {
  index: string;
  label: string;
  className?: string;
}

export function SectionMarker({ index, label, className = '' }: SectionMarkerProps) {
  return (
    <div className={`inline-flex items-center gap-3 ${className}`}>
      <span className="h-[1px] w-6 bg-[#C65E3D]" aria-hidden="true" />
      <span className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.18em] text-[#77766F] uppercase">
        <span className="text-[#C65E3D]">{index}</span>
        <span className="mx-2 text-[#D8D4C8]">/</span>
        <span>{label}</span>
      </span>
    </div>
  );
}
