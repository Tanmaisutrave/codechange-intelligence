import { AlertCircle, Cpu } from 'lucide-react';
import {
  MODEL_OVERVIEW_INFO,
  TRAINING_SUMMARY_ITEMS,
} from '../../data/modelInsightsData';

export function ModelOverviewCard() {
  const info = MODEL_OVERVIEW_INFO;

  return (
    <section
      aria-label="Model overview and training limitations"
      className="grid grid-cols-1 gap-6 lg:grid-cols-12"
    >
      {/* Left: Dark Obsidian Model Spec Sheet */}
      <div className="obsidian-grid-bg flex flex-col justify-between border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8] lg:col-span-7">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] pb-4">
            <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
              <Cpu className="h-3.5 w-3.5" />
              <span>Model Specification</span>
            </span>
            <span className="border border-[#D99442]/45 bg-[#D99442]/12 px-2.5 py-0.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#D99442] uppercase">
              {info.status}
            </span>
          </div>

          <h2 className="mt-4 font-[var(--font-serif)] text-3xl text-[#F3F1E8]">
            {info.modelName}
          </h2>
          <p className="mt-1 font-[var(--font-mono-label)] text-[12px] text-[#A8A69E]">
            {info.modelFamily}
          </p>

          <dl className="mt-6 grid grid-cols-2 gap-3 border-t border-[#31322C] pt-5 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-3">
            <div className="border border-[#31322C] bg-[#232420] p-3">
              <dt className="text-[9.5px] text-[#77766F] uppercase">Version</dt>
              <dd className="mt-1 text-[#F3F1E8]">{info.version}</dd>
            </div>
            <div className="border border-[#31322C] bg-[#232420] p-3">
              <dt className="text-[9.5px] text-[#77766F] uppercase">Features</dt>
              <dd className="mt-1 text-[#F3F1E8]">{info.featureCount} signals</dd>
            </div>
            <div className="col-span-2 border border-[#31322C] bg-[#232420] p-3 sm:col-span-1">
              <dt className="text-[9.5px] text-[#77766F] uppercase">
                Training Status
              </dt>
              <dd className="mt-1 text-[#D99442]">{info.lastTrainingDate}</dd>
            </div>
          </dl>
        </div>

        <div className="mt-5 border-t border-[#31322C] pt-4 font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
          Benchmark Corpus: {info.datasetSize}
        </div>
      </div>

      {/* Right: Training Summary & Limitations Notice */}
      <div className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-6 lg:col-span-5">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Training &amp; Evaluation Blueprint
          </span>
          <h3 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Planned Methodology Summary
          </h3>

          <dl className="mt-4 divide-y divide-[#D8D4C8]">
            {TRAINING_SUMMARY_ITEMS.map((item) => (
              <div key={item.label} className="py-2.5">
                <dt className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                  {item.label}
                </dt>
                <dd className="mt-1 text-[13px] leading-snug text-[#191A17]">
                  {item.value}
                </dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="mt-4 flex items-start gap-2.5 border border-[#D99442]/45 bg-[#D99442]/10 p-3.5">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#D99442]" />
          <p className="text-[12px] leading-relaxed text-[#191A17]">
            <strong>Model Limitations Notice:</strong> This screen displays
            illustrative evaluation metrics for design preview only. No trained
            classifier is connected or reporting real-world validation accuracy.
          </p>
        </div>
      </div>
    </section>
  );
}
