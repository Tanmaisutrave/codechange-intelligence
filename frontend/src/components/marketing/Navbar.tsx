import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Menu, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { NAV_ITEMS } from '../../data/landingData';
import { BrandMark } from '../common/BrandMark';
import { EditorialButton } from '../common/EditorialButton';
import type { ModalIntent } from '../common/PreviewModal';

interface NavbarProps {
  onOpenModal: (intent: ModalIntent) => void;
}

export function Navbar({ onOpenModal }: NavbarProps) {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activeHref, setActiveHref] = useState<string>('');
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 18);
      if (window.scrollY < 160) {
        setActiveHref('');
      }
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const sectionIds = NAV_ITEMS.map((item) => item.href.replace('#', ''));
    const elements = sectionIds
      .map((id) => document.getElementById(id))
      .filter((el): el is HTMLElement => el !== null);

    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);

        if (visible.length > 0) {
          setActiveHref(`#${visible[0].target.id}`);
        }
      },
      {
        rootMargin: '-25% 0px -55% 0px',
        threshold: [0.1, 0.25, 0.5],
      },
    );

    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileOpen]);

  const handleNavClick = (href: string) => {
    setActiveHref(href);
    setMobileOpen(false);
  };

  return (
    <header
      className={`sticky top-0 z-40 w-full border-b transition-colors duration-300 ${
        scrolled
          ? 'border-[#D8D4C8] bg-[#F3F1E8]/95 backdrop-blur-sm'
          : 'border-[#D8D4C8]/80 bg-[#F3F1E8]/80 backdrop-blur-[2px]'
      }`}
    >
      <div className="mx-auto flex h-16 max-w-[1280px] items-center justify-between px-5 sm:px-8 lg:px-10">
        <a
          href="#top"
          onClick={() => setActiveHref('')}
          aria-label="CodeChange Intelligence Home"
          className="shrink-0 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#C65E3D]"
        >
          <BrandMark />
        </a>

        <nav
          aria-label="Primary"
          className="hidden items-center gap-7 lg:flex xl:gap-9"
        >
          {NAV_ITEMS.map((item) => {
            const isActive = activeHref === item.href;
            return (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setActiveHref(item.href)}
                aria-current={isActive ? 'location' : undefined}
                className={`group relative py-1 text-[13px] font-medium tracking-[0.01em] transition-colors duration-200 ${
                  isActive ? 'text-[#C65E3D]' : 'text-[#77766F] hover:text-[#191A17]'
                }`}
              >
                <span>{item.label}</span>
                <span
                  aria-hidden="true"
                  className={`absolute right-0 -bottom-0.5 left-0 h-[1.5px] bg-[#C65E3D] transition-transform duration-200 origin-left ${
                    isActive ? 'scale-x-100' : 'scale-x-0 group-hover:scale-x-100'
                  }`}
                />
              </a>
            );
          })}
        </nav>

        <div className="hidden items-center gap-3 lg:flex">
          <EditorialButton
            variant="ghost"
            size="sm"
            onClick={() => onOpenModal('signin')}
            className="text-[#191A17]"
          >
            Sign In
          </EditorialButton>
          <EditorialButton
            variant="primary"
            size="sm"
            onClick={() => onOpenModal('get-started')}
          >
            Get Started
          </EditorialButton>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-navigation"
          aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
          className="inline-flex cursor-pointer items-center justify-center border border-[#D8D4C8] p-2 text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D] lg:hidden"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            id="mobile-navigation"
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
            transition={{ duration: prefersReducedMotion ? 0.1 : 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden border-t border-[#D8D4C8] bg-[#F3F1E8] lg:hidden"
          >
            <div className="mx-auto flex max-w-[1280px] flex-col px-5 py-5 sm:px-8">
              <nav aria-label="Mobile" className="flex flex-col divide-y divide-[#D8D4C8]/70">
                {NAV_ITEMS.map((item) => {
                  const isActive = activeHref === item.href;
                  return (
                    <a
                      key={item.href}
                      href={item.href}
                      onClick={() => handleNavClick(item.href)}
                      aria-current={isActive ? 'location' : undefined}
                      className={`flex items-center justify-between py-3.5 text-[15px] font-medium transition-colors ${
                        isActive
                          ? 'text-[#C65E3D]'
                          : 'text-[#191A17] hover:text-[#C65E3D]'
                      }`}
                    >
                      <span>{item.label}</span>
                      {isActive && (
                        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.16em] uppercase">
                          Active
                        </span>
                      )}
                    </a>
                  );
                })}
              </nav>
              <div className="mt-5 grid grid-cols-2 gap-3 border-t border-[#D8D4C8] pt-5">
                <EditorialButton
                  variant="secondary"
                  size="md"
                  onClick={() => {
                    setMobileOpen(false);
                    onOpenModal('signin');
                  }}
                >
                  Sign In
                </EditorialButton>
                <EditorialButton
                  variant="primary"
                  size="md"
                  onClick={() => {
                    setMobileOpen(false);
                    onOpenModal('get-started');
                  }}
                >
                  Get Started
                </EditorialButton>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
