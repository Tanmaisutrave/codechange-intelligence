import { CheckCircle2, Info, X } from 'lucide-react';

interface FeedbackBannerProps {
  message: string | null;
  tone?: 'success' | 'info';
  onDismiss: () => void;
}

export function FeedbackBanner({
  message,
  tone = 'success',
  onDismiss,
}: FeedbackBannerProps) {
  if (!message) return null;

  const isSuccess = tone === 'success';

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-between gap-3 border px-4 py-3 text-[13px] ${
        isSuccess
          ? 'border-[#72947B]/50 bg-[#72947B]/12 text-[#191A17]'
          : 'border-[#D8D4C8] bg-[#EAE7DC]/70 text-[#191A17]'
      }`}
    >
      <span className="inline-flex items-center gap-2">
        {isSuccess ? (
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#72947B]" />
        ) : (
          <Info className="h-4 w-4 shrink-0 text-[#C65E3D]" />
        )}
        <span>{message}</span>
      </span>

      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="cursor-pointer p-0.5 text-[#77766F] hover:text-[#191A17]"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
