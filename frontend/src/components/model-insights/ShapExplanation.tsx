import { ArrowRight, GitCommit, Info } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  SHAP_LOCAL_EXPLANATIONS,
  type ShapContributionItem,
} from '../../data/modelInsightsData';

interface ShapExplanationProps {
  initialCommitHash?: string | null;
}

export function ShapExplanation({ initialCommitHash }: ShapExplanationProps) {
  const [selectedHash, setSelectedHash] = useState<string>(() => {
    if (initialCommitHash) {
      const match = SHAP_LOCAL_EXPLANATIONS.find(
        (c) => c.commitHash === initialCommitHash,
      );
      if (match) return match.commitHash;
    }
    return SHAP_LOCAL_EXPLANATIONS[0].commitHash;
  });

  const activeCase = useMemo(() => {
    return (
      SHAP_LOCAL_EXPLANATIONS.find((c) => c.commitHash === selectedHash) ??
      SHAP_LOCAL_EXPLANATIONS[0]
    );
  }, [selectedHash]);

  const [selectedFeatureName, setSelectedFeatureName] = useState<string | null>(
    null,
  );

  const selectedFeature: ShapContributionItem = useMemo(() => {
    if (selectedFeatureName) {
      const found = activeCase.contributions.find(
        (c) => c.feature === selectedFeatureName,
      );
      if (found) return found;
    }
    return activeCase.contributions[0];
  }, [activeCase, selectedFeatureName]);

  // Compute waterfall cumulative segments from baseScore -> finalScore
  const waterfallSteps = useMemo(() => {
    return activeCase.contributions.map((item, index) => {
      const priorSum = activeCase.contributions
        .slice(0, index)
        .reduce((acc, entry) => acc + entry.contribution, 0);
      const start = activeCase.baseScore + priorSum;
      const end = start + item.contribution;
      return {
        ...item,
        start,
        end,
      };
    });
  }, [activeCase]);

  const positiveDrivers = activeCase.contributions.filter(
    (c) => c.contribution > 0,
  );
  const negativeDrivers = activeCase.contributions.filter(
    (c) => c.contribution < 0,
  );

  return (
    <section
      aria-label="SHAP local explainability"
      className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8] sm:p-7"
    >
      {/* Header + Commit Selector */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#31322C] pb-5 lg:flex-row lg:items-end">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.18em] text-[#C65E3D] uppercase">
            SHAP Explainability (Illustrative)
          </span>
          <h2 className="mt-2 font-[var(--font-serif)] text-3xl leading-tight text-[#F3F1E8] sm:text-4xl">
            Why This Change Is Risky
          </h2>
          <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-[#A8A69E]">
            SHAP breaks an overall score into transparent feature contributions—showing
            how much each signal pushed risk up from a baseline or helped stabilize it.
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label
            htmlFor="shap-commit-select"
            className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#A8A69E] uppercase"
          >
            Inspect Commit:
          </label>
          <select
            id="shap-commit-select"
            value={activeCase.commitHash}
            onChange={(e) => {
              setSelectedHash(e.target.value);
              setSelectedFeatureName(null);
            }}
            className="cursor-pointer rounded-[2px] border border-[#31322C] bg-[#141512] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#F3F1E8] focus:border-[#C65E3D] focus:outline-none"
          >
            {SHAP_LOCAL_EXPLANATIONS.map((c) => (
              <option key={c.commitHash} value={c.commitHash}>
                {c.commitHash} · {c.repoId} ({c.finalScore}/100)
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Commit Summary Strip */}
      <div className="mt-5 grid grid-cols-1 gap-4 border-b border-[#31322C] pb-5 sm:grid-cols-4">
        <div className="border border-[#31322C] bg-[#141512] p-3.5 sm:col-span-2">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-[var(--font-mono-code)] text-[12px] text-[#C65E3D]">
              <GitCommit className="h-3.5 w-3.5" />
              {activeCase.commitHash}
            </span>
            <Link
              to={`/app/commits?commit=${activeCase.commitHash}`}
              className="inline-flex items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E] uppercase hover:text-[#C65E3D]"
            >
              <span>Inspect diff</span>
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <p className="mt-1.5 text-[13.5px] font-medium text-[#F3F1E8]">
            {activeCase.message}
          </p>
        </div>

        <div className="border border-[#31322C] bg-[#232420] p-3.5">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            Base Risk Score
          </span>
          <span className="mt-1 block font-[var(--font-serif)] text-3xl leading-none text-[#D8D4C8]">
            {activeCase.baseScore}
            <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
              /100
            </span>
          </span>
        </div>

        <div className="border border-[#31322C] bg-[#232420] p-3.5">
          <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
            Final Illustrative Score
          </span>
          <span
            className="mt-1 block font-[var(--font-serif)] text-3xl leading-none"
            style={{
              color:
                activeCase.finalScore >= 70
                  ? '#D95749'
                  : activeCase.finalScore >= 40
                    ? '#D99442'
                    : '#72947B',
            }}
          >
            {activeCase.finalScore}
            <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
              /100
            </span>
          </span>
        </div>
      </div>

      {/* Main Split: Horizontal Waterfall Chart + Interactive Feature Inspector */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Waterfall Chart */}
        <div className="space-y-2.5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-1">
            <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
              Waterfall Attribution (Click Feature to Explain)
            </span>
            <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
              +{positiveDrivers.length} upward · {negativeDrivers.length} reducing
            </span>
          </div>

          {/* Base Row */}
          <div className="grid grid-cols-12 items-center gap-2 border border-[#2C2D28] bg-[#141512] px-3 py-2 font-[var(--font-mono-label)] text-[11px]">
            <span className="col-span-4 text-[#A8A69E]">Base expectation</span>
            <div className="col-span-6 h-2.5 bg-[#232420]">
              <div
                className="h-full bg-[#77766F]"
                style={{ width: `${activeCase.baseScore}%` }}
              />
            </div>
            <span className="col-span-2 text-right text-[#D8D4C8]">
              {activeCase.baseScore}
            </span>
          </div>

          {/* Feature Contribution Waterfall Rows */}
          {waterfallSteps.map((step) => {
            const isPositive = step.contribution >= 0;
            const leftPct = Math.max(0, Math.min(step.start, step.end));
            const widthPct = Math.max(2, Math.abs(step.contribution));
            const isSelected = selectedFeature.feature === step.feature;
            const barColor = isPositive ? '#C65E3D' : '#72947B';

            return (
              <button
                key={step.feature}
                type="button"
                onClick={() => setSelectedFeatureName(step.feature)}
                aria-pressed={isSelected}
                className={`grid w-full cursor-pointer grid-cols-12 items-center gap-2 border px-3 py-2.5 text-left font-[var(--font-mono-label)] text-[11px] transition-colors ${
                  isSelected
                    ? 'border-[#C65E3D] bg-[#242520]'
                    : 'border-[#2C2D28] bg-[#161714] hover:border-[#77766F]'
                }`}
              >
                <span className="col-span-4 truncate text-[#F3F1E8]">
                  {step.feature}
                </span>

                <div className="relative col-span-6 h-3 bg-[#232420]">
                  <div
                    className="absolute top-0 bottom-0"
                    style={{
                      left: `${leftPct}%`,
                      width: `${Math.min(100 - leftPct, widthPct)}%`,
                      backgroundColor: barColor,
                    }}
                  />
                </div>

                <span
                  className="col-span-2 text-right font-medium"
                  style={{ color: barColor }}
                >
                  {isPositive ? `+${step.contribution}` : step.contribution}
                </span>
              </button>
            );
          })}

          {/* Final Score Row */}
          <div className="grid grid-cols-12 items-center gap-2 border border-[#31322C] bg-[#232420] px-3 py-2.5 font-[var(--font-mono-label)] text-[11px]">
            <span className="col-span-4 font-medium text-[#F3F1E8]">
              Final estimate
            </span>
            <div className="col-span-6 h-2.5 bg-[#141512]">
              <div
                className="h-full bg-[#D95749]"
                style={{
                  width: `${activeCase.finalScore}%`,
                  backgroundColor:
                    activeCase.finalScore >= 70
                      ? '#D95749'
                      : activeCase.finalScore >= 40
                        ? '#D99442'
                        : '#72947B',
                }}
              />
            </div>
            <span className="col-span-2 text-right font-medium text-[#F3F1E8]">
              {activeCase.finalScore}/100
            </span>
          </div>
        </div>

        {/* Selected Feature Explanation */}
        <div className="flex flex-col justify-between border border-[#31322C] bg-[#141512] p-5 lg:col-span-5">
          <div>
            <div className="flex items-center justify-between gap-2 border-b border-[#31322C] pb-3">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                Feature Explanation
              </span>
              <span
                className="font-[var(--font-mono-label)] text-[12px] font-medium"
                style={{
                  color:
                    selectedFeature.contribution >= 0 ? '#C65E3D' : '#72947B',
                }}
              >
                {selectedFeature.contribution >= 0
                  ? `+${selectedFeature.contribution} pts`
                  : `${selectedFeature.contribution} pts`}
              </span>
            </div>

            <h3 className="mt-4 font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
              {selectedFeature.feature}
            </h3>

            <div className="mt-4 space-y-4">
              <div>
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
                  Why It Affects Risk
                </span>
                <p className="mt-1 text-[13.5px] leading-relaxed text-[#D8D4C8]">
                  {selectedFeature.why}
                </p>
              </div>

              <div className="border border-[#2C2D28] bg-[#1B1C19] p-3.5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#D99442] uppercase">
                  Illustrative Commit Signal
                </span>
                <p className="mt-1 text-[13px] leading-relaxed text-[#A8A69E]">
                  {selectedFeature.realWorldExample}
                </p>
              </div>
            </div>
          </div>

          <div className="mt-5 flex items-start gap-2 border-t border-[#31322C] pt-4">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#77766F]" />
            <p className="text-[11.5px] leading-relaxed text-[#77766F]">
              All SHAP contributions above are illustrative values designed to
              demonstrate how individual prediction explanations will be surfaced.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
