import type { ReactNode } from 'react';
import type { ModalIntent } from '../components/common/PreviewModal';
import { Footer } from '../components/marketing/Footer';
import { Navbar } from '../components/marketing/Navbar';

interface MarketingLayoutProps {
  children: ReactNode;
  onOpenModal: (intent: ModalIntent) => void;
}

export function MarketingLayout({ children, onOpenModal }: MarketingLayoutProps) {
  return (
    <div className="flex min-h-screen flex-col bg-[#F3F1E8] text-[#191A17]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:border focus:border-[#C65E3D] focus:bg-[#F3F1E8] focus:px-4 focus:py-2 focus:text-sm focus:text-[#191A17]"
      >
        Skip to content
      </a>
      <Navbar onOpenModal={onOpenModal} />
      <main id="main-content" className="flex-1">
        {children}
      </main>
      <Footer />
    </div>
  );
}
