import type { ButtonHTMLAttributes, ReactNode } from 'react';

type ButtonVariant = 'primary' | 'secondary' | 'ghost';
type ButtonSize = 'sm' | 'md' | 'lg';

interface EditorialButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-[#C65E3D] text-[#F3F1E8] border border-[#C65E3D] hover:bg-[#A94C31] hover:border-[#A94C31]',
  secondary:
    'bg-transparent text-[#191A17] border border-[#191A17]/30 hover:border-[#C65E3D] hover:text-[#C65E3D]',
  ghost:
    'bg-transparent text-[#191A17] border border-transparent hover:text-[#C65E3D]',
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'px-3.5 py-2 text-[12px] tracking-[0.06em]',
  md: 'px-5 py-3 text-[13px] tracking-[0.04em]',
  lg: 'px-6 py-3.5 text-[14px] tracking-[0.04em]',
};

export function EditorialButton({
  variant = 'primary',
  size = 'md',
  className = '',
  children,
  type = 'button',
  ...props
}: EditorialButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex cursor-pointer items-center justify-center gap-2 rounded-[2px] font-medium transition-colors duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
