import { BarChart2, ChevronDown, Info } from 'lucide-react';
import { useState } from 'react';
import type { GlobalFeatureImportanceItem } from '../../types/api';
import { getFeatureDescription } from '../../utils/featureDescriptions';
import { EmptyState } from '../app/EmptyState';

export interface GlobalFeatureImportanceProps {
  items: GlobalFeatureImportanceItem[];
  selectedModelName: string;
}

export function GlobalFeatureImportance({
  items,
  selectedModelName,
}: GlobalFeatureImportanceProps) {
  const [showAll, setShowAll] = useState(false);
  const [expandedFeature, setExpandedFeature] = useState<string | null>(null);

  if (items.length === 0) {
    return (
      <section
        aria-labelledby="global-shap-heading"
        className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
      >
        <div className="border-b border-[#D8D4C8] pb-4">
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            Overall Model Explanation (Global SHAP)
          </span>
          <h3
            id="global-shap-heading"
            className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]"
          >
            Which Features Influence the Model Most?
          </h3>
        </div>
        <div className="mt-4">
          <EmptyState
            icon={BarChart2}
            eyebrow="Global SHAP Unavailable"
            title="Global feature importance data is unavailable"
            description="No TreeSHAP global importance ranking was returned by GET /api/v1/metrics. Placeholder importance values are never substituted."
            statusLabel="Unavailable"
            plannedCapabilities={[
              'Displays verified TreeSHAP mean |SHAP| feature rankings when generated.',
            ]}
          />
        </div>
      </section>
    );
  }

  const totalAbsShap = items.reduce((sum, item) => sum + Math.max(0, item.mean_abs_shap), 0);
  const maxImp = items[0]?.mean_abs_shap || 0.05;
  const visibleItems = showAll ? items : items.slice(0, 12);

  return (
    <section
      aria-labelledby="global-shap-heading"
      className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="flex flex-col justify-between gap-3 border-b border-[#D8D4C8] pb-4 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <BarChart2 className="h-3.5 w-3.5" />
            <span>Overall Model Explanation (Global TreeSHAP)</span>
          </span>
          <h3
            id="global-shap-heading"
            className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]"
          >
            Which Features Influence the Model Most?
          </h3>
          <p className="mt-1.5 text-[13.5px] text-[#5C5B55]">
            Ranked by mean absolute SHAP impact (|SHAP|) across training-background commits for{' '}
            <span className="font-[var(--font-mono-code)] text-[#191A17]">{selectedModelName}</span>
            . Higher values indicate stronger overall influence on predicted defect risk.
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <span className="border border-[#D8D4C8] bg-[#EAE7DC]/65 px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#5C5B55] uppercase">
            Showing {visibleItems.length} of {items.length} Ranked Features
          </span>
          {items.length > 12 && (
            <button
              type="button"
              onClick={() => setShowAll((prev) => !prev)}
              className="cursor-pointer border border-[#D8D4C8] bg-[#EAE7DC]/55 px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] text-[#191A17] uppercase hover:border-[#C65E3D] hover:text-[#C65E3D]"
            >
              {showAll ? 'Show Top 12' : `Show All (${items.length})`}
            </button>
          )}
        </div>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-3.5 md:grid-cols-2">
        {visibleItems.map((item) => {
          const widthPct = Math.max(4, Math.round((item.mean_abs_shap / maxImp) * 100));
          const relativeSharePct =
            totalAbsShap > 0 ? (item.mean_abs_shap / totalAbsShap) * 100 : 0;
          const desc = getFeatureDescription(item.feature);
          const isExpanded = expandedFeature === item.feature;

          return (
            <article
              key={item.feature}
              className="border border-[#D8D4C8] bg-[#EAE7DC]/40 p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-[var(--font-mono-label)] text-[11px] font-semibold text-[#C65E3D]">
                      #{item.rank}
                    </span>
                    <span className="text-[14px] font-medium text-[#191A17]">{desc.label}</span>
                    <span className="border border-[#D8D4C8] bg-[#F3F1E8] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#5C5B55] uppercase">
                      {desc.group}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate font-[var(--font-mono-code)] text-[11px] text-[#77766F]">
                    {item.feature}
                  </p>
                </div>

                <div className="shrink-0 text-right">
                  <span
                    className="block font-[var(--font-mono-label)] text-[12px] font-medium text-[#191A17]"
                    title="Mean absolute SHAP probability contribution"
                  >
                    {item.mean_abs_shap.toFixed(4)}
                  </span>
                  <span className="font-[var(--font-mono-label)] text-[10px] text-[#5C5B55]">
                    {relativeSharePct.toFixed(1)}% share
                  </span>
                </div>
              </div>

              <div className="mt-2.5 h-1.5 w-full bg-[#D8D4C8]">
                <div
                  className="h-full bg-[#C65E3D] transition-all"
                  style={{ width: `${widthPct}%` }}
                />
              </div>

              <p className="mt-2.5 text-[12.5px] leading-relaxed text-[#5C5B55]">
                {desc.description}
              </p>

              <button
                type="button"
                onClick={() =>
                  setExpandedFeature((prev) => (prev === item.feature ? null : item.feature))
                }
                aria-expanded={isExpanded}
                className="mt-2 inline-flex cursor-pointer items-center gap-1 font-[var(--font-mono-label)] text-[10px] text-[#C65E3D] uppercase hover:text-[#191A17]"
              >
                <Info className="h-3 w-3" />
                <span>{isExpanded ? 'Hide distribution stats' : 'Contribution stats'}</span>
                <ChevronDown
                  className={`h-3 w-3 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                />
              </button>

              {isExpanded && (
                <dl className="mt-2 grid grid-cols-3 gap-2 border-t border-[#D8D4C8] pt-2 font-[var(--font-mono-label)] text-[10.5px]">
                  <div>
                    <dt className="text-[#77766F] uppercase">Mean SHAP</dt>
                    <dd className="text-[#191A17]">
                      {item.mean_shap >= 0 ? '+' : ''}
                      {item.mean_shap.toFixed(4)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#B83B2E] uppercase">+Risk Share</dt>
                    <dd className="text-[#191A17]">{(item.positive_share * 100).toFixed(0)}%</dd>
                  </div>
                  <div>
                    <dt className="text-[#4B6B54] uppercase">−Risk Share</dt>
                    <dd className="text-[#191A17]">{(item.negative_share * 100).toFixed(0)}%</dd>
                  </div>
                </dl>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
