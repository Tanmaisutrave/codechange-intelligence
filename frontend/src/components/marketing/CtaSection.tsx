import { ArrowRight } from 'lucide-react';
import { EditorialButton } from '../common/EditorialButton';
import { MotionReveal } from '../common/MotionReveal';
import type { ModalIntent } from '../common/PreviewModal';
import { SectionMarker } from '../common/SectionMarker';

interface CtaSectionProps {
  onOpenModal: (intent: ModalIntent) => void;
}

export function CtaSection({ onOpenModal }: CtaSectionProps) {
  return (
    <section className="relative bg-[#F3F1E8] py-20 sm:py-24 lg:py-28">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <MotionReveal>
          <div className="forensic-grid-bg border border-[#D8D4C8] bg-[#F3F1E8] p-8 sm:p-12 lg:p-16">
            <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <SectionMarker index="04" label="Ready For Review" />
                <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.4rem,4.8vw,4rem)] leading-[1.02] tracking-[-0.02em] text-[#191A17]">
                  Make every <span className="italic text-[#C65E3D]">code change</span>{' '}
                  count.
                </h2>
                <p className="mt-4 max-w-xl text-[16px] leading-[1.68] text-[#77766F] sm:text-[17px]">
                  Understand software risk before it reaches production.
                </p>
              </div>

              <div className="flex flex-col items-start gap-3 lg:col-span-4 lg:items-end">
                <EditorialButton
                  variant="primary"
                  size="lg"
                  onClick={() => onOpenModal('analyze')}
                  className="w-full sm:w-auto"
                >
                  <span>Start Your Analysis</span>
                  <ArrowRight className="h-4 w-4" />
                </EditorialButton>
                <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#77766F] uppercase">
                  Phase 1 Interactive Preview Available
                </span>
              </div>
            </div>
          </div>
        </MotionReveal>
      </div>
    </section>
  );
}
