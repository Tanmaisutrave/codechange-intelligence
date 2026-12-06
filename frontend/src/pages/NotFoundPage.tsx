import { ArrowLeft, LayoutDashboard } from 'lucide-react';
import { Link } from 'react-router-dom';
import { BrandMark } from '../components/common/BrandMark';

export function NotFoundPage() {
  return (
    <div className="forensic-grid-bg flex min-h-screen flex-col justify-between bg-[#F3F1E8] px-5 py-10 text-[#191A17] sm:px-8">
      <header className="mx-auto w-full max-w-[1280px]">
        <Link
          to="/"
          aria-label="CodeChange Intelligence Home"
          className="inline-flex focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#C65E3D]"
        >
          <BrandMark />
        </Link>
      </header>

      <main className="mx-auto my-12 w-full max-w-2xl border border-[#D8D4C8] bg-[#F3F1E8] p-8 sm:p-12">
        <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.18em] text-[#C65E3D] uppercase">
          404 · Route Not Found
        </span>
        <h1 className="mt-4 font-[var(--font-serif)] text-4xl leading-tight text-[#191A17] sm:text-5xl">
          This route isn&apos;t in the{' '}
          <span className="italic text-[#C65E3D]">workspace index.</span>
        </h1>
        <p className="mt-4 text-[15.5px] leading-relaxed text-[#77766F]">
          The requested path does not match an active marketing section or
          engineering intelligence screen.
        </p>

        <div className="mt-8 flex flex-col gap-3 border-t border-[#D8D4C8] pt-6 sm:flex-row">
          <Link
            to="/"
            className="inline-flex items-center justify-center gap-2 rounded-[2px] border border-[#191A17]/30 px-5 py-2.5 text-[13.5px] font-medium text-[#191A17] transition-colors hover:border-[#C65E3D] hover:text-[#C65E3D]"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Back to Marketing Home</span>
          </Link>

          <Link
            to="/app"
            className="inline-flex items-center justify-center gap-2 rounded-[2px] border border-[#C65E3D] bg-[#C65E3D] px-5 py-2.5 text-[13.5px] font-medium text-[#F3F1E8] transition-colors hover:border-[#A94C31] hover:bg-[#A94C31]"
          >
            <LayoutDashboard className="h-4 w-4" />
            <span>Open Demo Workspace</span>
          </Link>
        </div>
      </main>

      <footer className="mx-auto w-full max-w-[1280px] font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
        CodeChange Intelligence · Predict · Explain · Prevent
      </footer>
    </div>
  );
}
