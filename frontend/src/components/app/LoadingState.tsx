interface LoadingStateProps {
  label?: string;
}

export function LoadingState({
  label = 'Loading workspace module...',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="border border-[#D8D4C8] bg-[#F3F1E8] p-8"
    >
      <div className="flex items-center gap-3">
        <span
          className="h-2 w-2 animate-pulse rounded-full bg-[#C65E3D]"
          aria-hidden="true"
        />
        <span className="font-[var(--font-mono-label)] text-[11.5px] tracking-[0.14em] text-[#77766F] uppercase">
          {label}
        </span>
      </div>
      <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="h-20 border border-[#D8D4C8] bg-[#EAE7DC]/55" />
        <div className="h-20 border border-[#D8D4C8] bg-[#EAE7DC]/55" />
        <div className="h-20 border border-[#D8D4C8] bg-[#EAE7DC]/55" />
      </div>
    </div>
  );
}
