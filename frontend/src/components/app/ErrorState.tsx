import { AlertTriangle, RotateCcw } from 'lucide-react';
import { Link } from 'react-router-dom';

interface ErrorStateProps {
  title?: string;
  description?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Unable to render this view',
  description = 'An unexpected client error occurred while preparing this workspace surface.',
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="border border-[#D95749]/45 bg-[#F3F1E8] p-6 sm:p-8"
    >
      <div className="flex items-start gap-3">
        <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center border border-[#D95749]/40 bg-[#D95749]/10 text-[#D95749]">
          <AlertTriangle className="h-4 w-4" />
        </span>
        <div>
          <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] text-[#D95749] uppercase">
            Workspace Error State
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            {title}
          </h2>
          <p className="mt-2 max-w-xl text-[14px] leading-relaxed text-[#77766F]">
            {description}
          </p>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-4 py-2 text-[13px] font-medium text-[#F3F1E8] hover:bg-[#A94C31]"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Retry</span>
              </button>
            )}
            <Link
              to="/app"
              className="inline-flex items-center rounded-[2px] border border-[#D8D4C8] px-4 py-2 text-[13px] font-medium text-[#191A17] hover:border-[#C65E3D] hover:text-[#C65E3D]"
            >
              Return to Overview
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
