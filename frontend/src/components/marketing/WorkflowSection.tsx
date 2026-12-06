import { CheckCircle2, GitBranch, ShieldAlert } from 'lucide-react';
import { ILLUSTRATIVE_COMMITS } from '../../data/landingData';
import { WORKFLOW_STEPS, type WorkflowStepData } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';
import { RiskScale } from '../visualizations/RiskScale';
import { ShapAttribution } from '../visualizations/ShapAttribution';

function GitHubMark() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden="true"
      className="h-4 w-4"
    >
      <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z" />
    </svg>
  );
}

function StepVisual({ visualType }: { visualType: WorkflowStepData['visualType'] }) {
  const sampleCommit = ILLUSTRATIVE_COMMITS[0];

  if (visualType === 'connect') {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
        <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 items-center justify-center border border-[#D8D4C8] bg-[#1B1C19] text-[#F3F1E8]">
              <GitHubMark />
            </span>
            <div>
              <p className="font-[var(--font-mono-code)] text-[13px] font-medium text-[#191A17]">
                acme-core / payment-service
              </p>
              <p className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                GitHub Repository Connector · Illustrative
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 border border-[#72947B]/40 bg-[#72947B]/12 px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#72947B]">
            <CheckCircle2 className="h-3 w-3" />
            INDEXED
          </span>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 font-[var(--font-mono-label)] text-[11px]">
          <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-3">
            <span className="block text-[9.5px] text-[#77766F] uppercase">
              Tracked Branch
            </span>
            <span className="mt-1 inline-flex items-center gap-1.5 text-[#191A17]">
              <GitBranch className="h-3.5 w-3.5 text-[#C65E3D]" />
              main
            </span>
          </div>
          <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-3">
            <span className="block text-[9.5px] text-[#77766F] uppercase">
              Commit Depth
            </span>
            <span className="mt-1 block text-[#191A17]">2,480 commits</span>
          </div>
        </div>

        <div className="mt-4">
          <div className="mb-1.5 flex items-center justify-between font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
            <span>HISTORY &amp; AST SYNC</span>
            <span className="text-[#191A17]">100%</span>
          </div>
          <div className="h-1.5 w-full bg-[#EAE7DC]">
            <div className="h-full w-full bg-[#72947B]" />
          </div>
        </div>
      </div>
    );
  }

  if (visualType === 'extract') {
    return (
      <div className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-3">
          <span className="font-[var(--font-mono-code)] text-[12px] text-[#F3F1E8]">
            src/auth/token.ts
          </span>
          <span className="font-[var(--font-mono-label)] text-[10px] text-[#C65E3D]">
            CHURN: 14 EDITS · CC +5
          </span>
        </div>

        <div className="mt-3 overflow-x-auto bg-[#141512] p-3 font-[var(--font-mono-code)] text-[11px] leading-[1.6]">
          <div className="flex gap-3 text-[#A8A69E]">
            <span className="w-6 text-right text-[#66675F] select-none">88</span>
            <span className="text-[#66675F]"> </span>
            <span>export function verifyWindow(token: TokenPayload) {'{'}</span>
          </div>
          <div className="flex gap-3 bg-[#D95749]/15 text-[#F2BEB8]">
            <span className="w-6 text-right text-[#66675F] select-none">89</span>
            <span className="text-[#D95749]">-</span>
            <span>  return token.exp &gt; Date.now();</span>
          </div>
          <div className="flex gap-3 bg-[#72947B]/15 text-[#D5E2D8]">
            <span className="w-6 text-right text-[#66675F] select-none">90</span>
            <span className="text-[#72947B]">+</span>
            <span>  if (clockSkew(token) &gt; MAX_DRIFT_MS) return false;</span>
          </div>
          <div className="flex gap-3 bg-[#72947B]/15 text-[#D5E2D8]">
            <span className="w-6 text-right text-[#66675F] select-none">91</span>
            <span className="text-[#72947B]">+</span>
            <span>  return revocationCache.hasValid(token.jti);</span>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-2 font-[var(--font-mono-label)] text-[10px]">
          <span className="border border-[#31322C] bg-[#232420] px-2 py-1 text-[#D8D4C8]">
            +2 AST branches
          </span>
          <span className="border border-[#31322C] bg-[#232420] px-2 py-1 text-[#D99442]">
            3 prior bug fixes
          </span>
          <span className="border border-[#31322C] bg-[#232420] px-2 py-1 text-[#C65E3D]">
            5 dependent callers
          </span>
        </div>
      </div>
    );
  }

  if (visualType === 'predict') {
    return (
      <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6">
        <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              Defect Risk Prediction
            </span>
            <p className="mt-1 font-[var(--font-mono-code)] text-[13px] font-medium text-[#191A17]">
              Commit 8f4a92c · Authentication
            </p>
          </div>
          <span className="border border-[#D95749]/40 bg-[#D95749]/10 px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] font-medium text-[#D95749]">
            HIGH RISK
          </span>
        </div>

        <div className="mt-5">
          <RiskScale score={78} label="Predicted Defect Probability" />
        </div>

        <div className="mt-2 grid grid-cols-2 gap-3 border-t border-[#D8D4C8] pt-4 font-[var(--font-mono-label)] text-[11px]">
          <div>
            <span className="block text-[9.5px] text-[#77766F] uppercase">
              Model Architecture
            </span>
            <span className="mt-0.5 block text-[#191A17]">Ensemble (Planned)</span>
          </div>
          <div>
            <span className="block text-[9.5px] text-[#77766F] uppercase">
              Threshold Band
            </span>
            <span className="mt-0.5 block text-[#D95749]">70–100 Critical Review</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-6">
      <ShapAttribution
        features={sampleCommit.shap.slice(0, 3)}
        dark
        title="Top Contributing Factors"
      />

      <div className="mt-5 border-t border-[#31322C] pt-4">
        <div className="flex items-start gap-2.5">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#D99442]" />
          <div>
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D99442] uppercase">
              Recommended Testing Focus
            </span>
            <p className="mt-1 text-[13px] leading-relaxed text-[#D8D4C8]">
              Expand boundary tests for clock-skew expiry and revocation cache
              race conditions in <code className="text-[#F3F1E8]">src/auth/token.ts</code>.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function WorkflowSection() {
  return (
    <section
      id="how-it-works"
      className="scroll-mt-16 border-b border-[#D8D4C8] bg-[#F3F1E8] py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        <div className="grid grid-cols-1 gap-6 border-b border-[#D8D4C8] pb-12 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="02" label="How It Works" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.4vw,3.8rem)] leading-[1.02] tracking-[-0.015em] text-[#191A17]">
              From a commit to a{' '}
              <span className="italic text-[#C65E3D]">clearer decision.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[16px] leading-[1.68] text-[#77766F]">
              Four transparent stages trace every repository change from raw Git
              history to explainable testing priorities.
            </p>
          </MotionReveal>
        </div>

        {/* Four Alternating Workflow Steps with Thin Connecting Spine */}
        <div className="relative mt-14 space-y-14 lg:space-y-20">
          {/* Vertical Spine on Desktop */}
          <div
            aria-hidden="true"
            className="absolute top-6 bottom-6 left-1/2 hidden w-[1px] -translate-x-1/2 bg-[#D8D4C8] lg:block"
          />

          {WORKFLOW_STEPS.map((step, index) => {
            const isReversed = index % 2 === 1;
            return (
              <MotionReveal
                key={step.number}
                delay={0.06}
                className="relative grid grid-cols-1 items-center gap-8 lg:grid-cols-12 lg:gap-14"
              >
                {/* Center Connector Node on Desktop */}
                <div
                  aria-hidden="true"
                  className="absolute top-1/2 left-1/2 z-10 hidden h-7 w-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center border border-[#C65E3D] bg-[#F3F1E8] font-[var(--font-mono-label)] text-[10px] font-medium text-[#C65E3D] lg:flex"
                >
                  {step.number}
                </div>

                {/* Editorial Text Side */}
                <div
                  className={`lg:col-span-5 ${
                    isReversed ? 'lg:order-2 lg:col-start-8' : 'lg:order-1'
                  }`}
                >
                  <div className="flex items-baseline gap-4">
                    <span className="font-[var(--font-serif)] text-5xl leading-none text-[#C65E3D] sm:text-6xl">
                      {step.number}
                    </span>
                    <span className="font-[var(--font-mono-label)] text-[11px] tracking-[0.16em] text-[#77766F] uppercase">
                      {step.eyebrow}
                    </span>
                  </div>

                  <h3 className="mt-4 font-[var(--font-serif)] text-[30px] leading-[1.1] tracking-[-0.01em] text-[#191A17] sm:text-[34px]">
                    {step.title.charAt(0) + step.title.slice(1).toLowerCase()}
                  </h3>

                  <p className="mt-3.5 max-w-md text-[15.5px] leading-[1.7] text-[#77766F]">
                    {step.description}
                  </p>
                </div>

                {/* Technical Visual Side */}
                <div
                  className={`lg:col-span-5 ${
                    isReversed ? 'lg:order-1' : 'lg:order-2 lg:col-start-8'
                  }`}
                >
                  <StepVisual visualType={step.visualType} />
                </div>
              </MotionReveal>
            );
          })}
        </div>
      </div>
    </section>
  );
}
