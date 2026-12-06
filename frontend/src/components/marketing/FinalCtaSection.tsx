import { ArrowRight } from 'lucide-react';
import { EditorialButton } from '../common/EditorialButton';
import { MotionReveal } from '../common/MotionReveal';
import type { ModalIntent } from '../common/PreviewModal';
import { SectionMarker } from '../common/SectionMarker';

interface FinalCtaSectionProps {
  onOpenModal: (intent: ModalIntent) => void;
}

export function FinalCtaSection({ onOpenModal }: FinalCtaSectionProps) {
  return (
    <section className="bg-[#F3F1E8] py-20 sm:py-24 lg:py-28">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <MotionReveal>
          <div className="forensic-grid-bg border border-[#D8D4C8] bg-[#F3F1E8] p-8 sm:p-12 lg:p-16">
            <div className="grid grid-cols-1 items-end gap-10 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <SectionMarker index="07" label="Next Step" />
                <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.45rem,4.8vw,4.1rem)] leading-[1.01] tracking-[-0.02em] text-[#191A17]">
                  See what your next commit{' '}
                  <span className="italic text-[#C65E3D]">might be hiding.</span>
                </h2>
                <p className="mt-4 max-w-xl text-[16px] leading-[1.7] text-[#77766F] sm:text-[17px]">
                  Bring your repository. Explore its history. Discover the
                  signals behind your code changes.
                </p>
              </div>

              <div className="flex flex-col gap-3 sm:flex-row lg:col-span-5 lg:flex-col lg:items-end xl:flex-row xl:justify-end">
                <EditorialButton
                  variant="primary"
                  size="lg"
                  onClick={() => onOpenModal('analyze')}
                  className="w-full sm:w-auto"
                >
                  <span>Analyze Your Repository</span>
                  <ArrowRight className="h-4 w-4" />
                </EditorialButton>

                <a
                  href="#methodology"
                  className="inline-flex items-center justify-center rounded-[2px] border border-[#191A17]/30 bg-transparent px-6 py-3.5 text-[14px] font-medium tracking-[0.04em] text-[#191A17] transition-colors duration-200 hover:border-[#C65E3D] hover:text-[#C65E3D]"
                >
                  Explore the Methodology
                </a>
              </div>
            </div>
          </div>
        </MotionReveal>
      </div>
    </section>
  );
}
