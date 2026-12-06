import { ArrowUpRight } from 'lucide-react';
import { FOOTER_NAV_LINKS } from '../../data/marketingData';
import { BrandMark } from '../common/BrandMark';

export function Footer() {
  return (
    <footer className="border-t border-[#D8D4C8] bg-[#EAE7DC]/60 text-[#191A17]">
      <div className="mx-auto max-w-[1280px] px-5 py-14 sm:px-8 sm:py-16 lg:px-10">
        <div className="grid grid-cols-1 gap-12 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <BrandMark />
            <p className="mt-5 font-[var(--font-serif)] text-2xl tracking-[-0.01em] text-[#191A17]">
              Smarter Code.{' '}
              <span className="italic text-[#C65E3D]">Safer Deployments.</span>
            </p>
            <p className="mt-3 max-w-sm text-[14px] leading-relaxed text-[#77766F]">
              Explainable defect-risk intelligence for engineering teams, code
              reviewers, and technical leads who inspect change before it ships.
            </p>
            <div className="mt-6 inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
              <span
                className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]"
                aria-hidden="true"
              />
              <span>Phase 2 · Marketing Platform Preview</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:col-span-7">
            <div>
              <h2 className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.18em] text-[#77766F] uppercase">
                Navigation
              </h2>
              <ul className="mt-4 space-y-3">
                {FOOTER_NAV_LINKS.map((link) => (
                  <li key={link.href}>
                    <a
                      href={link.href}
                      className="text-[14px] text-[#191A17] transition-colors hover:text-[#C65E3D]"
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h2 className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.18em] text-[#77766F] uppercase">
                Architecture
              </h2>
              <ul className="mt-4 space-y-3">
                <li>
                  <a
                    href="#hero-preview"
                    className="text-[14px] text-[#191A17] transition-colors hover:text-[#C65E3D]"
                  >
                    Hero Telemetry
                  </a>
                </li>
                <li>
                  <a
                    href="#risk-intelligence"
                    className="text-[14px] text-[#191A17] transition-colors hover:text-[#C65E3D]"
                  >
                    Risk Scale
                  </a>
                </li>
                <li>
                  <a
                    href="#methodology"
                    className="text-[14px] text-[#191A17] transition-colors hover:text-[#C65E3D]"
                  >
                    SHAP Pipeline
                  </a>
                </li>
              </ul>
            </div>

            <div>
              <h2 className="font-[var(--font-mono-label)] text-[11px] font-medium tracking-[0.18em] text-[#77766F] uppercase">
                Project
              </h2>
              <ul className="mt-4 space-y-3">
                <li>
                  <a
                    href="mailto:hello@codechange.dev"
                    className="inline-flex items-center gap-1 text-[14px] text-[#191A17] transition-colors hover:text-[#C65E3D]"
                  >
                    <span>Contact</span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#77766F]" />
                  </a>
                </li>
                <li>
                  <span
                    className="inline-flex items-center gap-2 text-[14px] text-[#77766F]"
                    title="Privacy documentation is scheduled for a future phase"
                  >
                    <span>Privacy</span>
                    <span className="border border-[#D8D4C8] bg-[#F3F1E8] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] uppercase">
                      Upcoming
                    </span>
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div className="mt-14 flex flex-col items-start justify-between gap-4 border-t border-[#D8D4C8] pt-6 sm:flex-row sm:items-center">
          <p className="font-[var(--font-mono-label)] text-[11px] tracking-[0.08em] text-[#77766F]">
            © 2026 CodeChange Intelligence. All rights reserved.
          </p>
          <p className="font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] text-[#77766F] uppercase">
            Predict · Explain · Prevent
          </p>
        </div>
      </div>
    </footer>
  );
}
