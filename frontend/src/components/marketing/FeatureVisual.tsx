import { CheckSquare, FileCode2, Square } from 'lucide-react';
import { useState } from 'react';
import {
  PRODUCT_SHOWCASE_DATA,
  type FeatureItemData,
} from '../../data/marketingData';
import { CommitTimeline } from '../visualizations/CommitTimeline';
import { DependencyGraph } from '../visualizations/DependencyGraph';
import { RiskScale } from '../visualizations/RiskScale';
import { ShapAttribution } from '../visualizations/ShapAttribution';

interface FeatureVisualProps {
  visualId: FeatureItemData['visualId'];
}

const TEST_RECOMMENDATIONS = [
  {
    id: 't1',
    severity: 'HIGH',
    color: '#D95749',
    text: 'Verify rotating token drift boundaries in src/auth/token.ts',
  },
  {
    id: 't2',
    severity: 'HIGH',
    color: '#D95749',
    text: 'Test concurrent revocation fallback in src/middleware/verify.ts',
  },
  {
    id: 't3',
    severity: 'MEDIUM',
    color: '#D99442',
    text: 'Validate Redis session cache invalidation in session.ts',
  },
];

export function FeatureVisual({ visualId }: FeatureVisualProps) {
  const [checkedIds, setCheckedIds] = useState<string[]>(['t1']);

  const toggleCheck = (id: string) => {
    setCheckedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  if (visualId === 'commit-risk') {
    return (
      <div className="space-y-4 border border-[#31322C] bg-[#141512] p-4 sm:p-5">
        <RiskScale score={78} label="Commit 8f4a92c · Simulated" dark />
        <div className="grid grid-cols-3 gap-2 border-t border-[#2C2D28] pt-3.5 text-center font-[var(--font-mono-label)] text-[10px]">
          <div className="border border-[#72947B]/35 bg-[#72947B]/10 py-2 text-[#72947B]">
            LOW · 0–39
          </div>
          <div className="border border-[#D99442]/35 bg-[#D99442]/10 py-2 text-[#D99442]">
            MED · 40–69
          </div>
          <div className="border border-[#D95749]/55 bg-[#D95749]/15 py-2 font-medium text-[#D95749]">
            HIGH · 70–100
          </div>
        </div>
      </div>
    );
  }

  if (visualId === 'file-risk') {
    return (
      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4">
        <div className="mb-2.5 flex items-center justify-between font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
          <span>File Explorer</span>
          <span>Risk Index</span>
        </div>
        <div className="space-y-2">
          {PRODUCT_SHOWCASE_DATA.files.map((file) => {
            const barColor =
              file.riskScore >= 70
                ? '#D95749'
                : file.riskScore >= 40
                  ? '#D99442'
                  : '#72947B';
            return (
              <div
                key={file.path}
                className="flex items-center justify-between gap-3 border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2"
              >
                <span className="flex min-w-0 items-center gap-2 font-[var(--font-mono-code)] text-[11px] text-[#191A17]">
                  <FileCode2
                    className="h-3.5 w-3.5 shrink-0"
                    style={{ color: barColor }}
                  />
                  <span className="truncate">{file.path}</span>
                </span>
                <span
                  className="shrink-0 font-[var(--font-mono-label)] text-[10.5px] font-medium"
                  style={{ color: barColor }}
                >
                  {file.riskScore}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  if (visualId === 'bug-patterns') {
    return <CommitTimeline />;
  }

  if (visualId === 'dependency-graph') {
    return <DependencyGraph dark />;
  }

  if (visualId === 'shap-ai') {
    return (
      <div className="border border-[#D8D4C8] bg-[#EAE7DC]/45 p-4 sm:p-5">
        <ShapAttribution
          features={PRODUCT_SHOWCASE_DATA.files[0].topDrivers}
          title="src/auth/token.ts · Attribution"
        />
      </div>
    );
  }

  return (
    <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-4">
      <div className="mb-3 flex items-center justify-between border-b border-[#D8D4C8] pb-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase">
        <span>Testing Priority Queue</span>
        <span>
          {checkedIds.length}/{TEST_RECOMMENDATIONS.length} Checked
        </span>
      </div>

      <div className="space-y-2">
        {TEST_RECOMMENDATIONS.map((item) => {
          const checked = checkedIds.includes(item.id);
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => toggleCheck(item.id)}
              aria-pressed={checked}
              className="flex w-full cursor-pointer items-start gap-2.5 border border-[#D8D4C8] bg-[#EAE7DC]/35 p-2.5 text-left transition-colors hover:border-[#C65E3D]"
            >
              {checked ? (
                <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-[#72947B]" />
              ) : (
                <Square className="mt-0.5 h-4 w-4 shrink-0 text-[#77766F]" />
              )}
              <span
                className={`flex-1 text-[12.5px] leading-snug ${
                  checked ? 'text-[#77766F] line-through' : 'text-[#191A17]'
                }`}
              >
                {item.text}
              </span>
              <span
                className="shrink-0 border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px]"
                style={{
                  color: item.color,
                  borderColor: `${item.color}66`,
                }}
              >
                {item.severity}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
