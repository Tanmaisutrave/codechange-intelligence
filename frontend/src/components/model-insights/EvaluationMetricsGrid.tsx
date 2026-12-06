import { ILLUSTRATIVE_EVAL_METRICS } from '../../data/modelInsightsData';

export function EvaluationMetricsGrid() {
  return (
    <section aria-label="Illustrative evaluation metrics">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
          Evaluation Metrics (Illustrative Benchmark)
        </span>
        <span className="font-[var(--font-mono-label)] text-[10px] text-[#D99442] uppercase">
          Not from a trained model
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {ILLUSTRATIVE_EVAL_METRICS.map((metric) => (
          <article
            key={metric.id}
            className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5"
          >
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                {metric.label}
              </span>
              <p className="mt-2 font-[var(--font-serif)] text-4xl leading-none text-[#191A17]">
                {metric.value}
              </p>
            </div>
            <p className="mt-3 border-t border-[#D8D4C8] pt-3 text-[12px] leading-relaxed text-[#77766F]">
              {metric.explanation}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}
