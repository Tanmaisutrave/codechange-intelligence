import { useState } from 'react';
import {
  ILLUSTRATIVE_CONFUSION_MATRIX,
  ILLUSTRATIVE_PR_CURVE,
  ILLUSTRATIVE_ROC_CURVE,
} from '../../data/modelInsightsData';

export function ModelPerformanceCharts() {
  const [hoveredRoc, setHoveredRoc] = useState<number | null>(null);
  const [hoveredPr, setHoveredPr] = useState<number | null>(null);

  const cm = ILLUSTRATIVE_CONFUSION_MATRIX;
  const width = 280;
  const height = 190;
  const pad = { top: 14, right: 16, bottom: 30, left: 36 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const rocPoints = ILLUSTRATIVE_ROC_CURVE.map((p) => ({
    ...p,
    sx: pad.left + p.fpr * plotW,
    sy: pad.top + (1 - p.tpr) * plotH,
  }));

  const prPoints = ILLUSTRATIVE_PR_CURVE.map((p) => ({
    ...p,
    sx: pad.left + p.recall * plotW,
    sy: pad.top + (1 - p.precision) * plotH,
  }));

  return (
    <section aria-label="Model performance visualizations">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* 1. Confusion Matrix */}
        <div className="flex flex-col justify-between border border-[#D8D4C8] bg-[#F3F1E8] p-5">
          <div>
            <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3">
              <div>
                <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Classification Matrix
                </span>
                <h3 className="mt-0.5 font-[var(--font-serif)] text-xl text-[#191A17]">
                  Confusion Matrix (Demo)
                </h3>
              </div>
              <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                n=1,600
              </span>
            </div>

            <div className="mt-5 grid grid-cols-3 gap-2 text-center font-[var(--font-mono-label)] text-[10px]">
              <div />
              <div className="text-[#77766F] uppercase">Pred: Risky</div>
              <div className="text-[#77766F] uppercase">Pred: Clean</div>

              <div className="flex items-center justify-end pr-2 text-right text-[#77766F] uppercase">
                Actual Risky
              </div>
              <div className="border border-[#72947B]/50 bg-[#72947B]/15 p-3">
                <span className="block font-[var(--font-serif)] text-2xl leading-none text-[#191A17]">
                  {cm.truePositive}
                </span>
                <span className="mt-1 block text-[9px] text-[#72947B]">
                  True Pos
                </span>
              </div>
              <div className="border border-[#D95749]/40 bg-[#D95749]/10 p-3">
                <span className="block font-[var(--font-serif)] text-2xl leading-none text-[#191A17]">
                  {cm.falseNegative}
                </span>
                <span className="mt-1 block text-[9px] text-[#D95749]">
                  False Neg
                </span>
              </div>

              <div className="flex items-center justify-end pr-2 text-right text-[#77766F] uppercase">
                Actual Clean
              </div>
              <div className="border border-[#D99442]/45 bg-[#D99442]/12 p-3">
                <span className="block font-[var(--font-serif)] text-2xl leading-none text-[#191A17]">
                  {cm.falsePositive}
                </span>
                <span className="mt-1 block text-[9px] text-[#D99442]">
                  False Pos
                </span>
              </div>
              <div className="border border-[#72947B]/50 bg-[#72947B]/15 p-3">
                <span className="block font-[var(--font-serif)] text-2xl leading-none text-[#191A17]">
                  {cm.trueNegative}
                </span>
                <span className="mt-1 block text-[9px] text-[#72947B]">
                  True Neg
                </span>
              </div>
            </div>
          </div>

          <p className="mt-4 border-t border-[#D8D4C8] pt-3 text-[12px] text-[#77766F]">
            Illustrative holdout distribution prioritizing recall on defect-prone commits.
          </p>
        </div>

        {/* 2. ROC Curve */}
        <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-5">
          <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3">
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                Discrimination
              </span>
              <h3 className="mt-0.5 font-[var(--font-serif)] text-xl text-[#191A17]">
                ROC Curve (AUC 0.88)
              </h3>
            </div>
            <span className="font-[var(--font-mono-label)] text-[10px] text-[#C65E3D]">
              {hoveredRoc !== null
                ? `TPR ${rocPoints[hoveredRoc].tpr.toFixed(2)} / FPR ${rocPoints[hoveredRoc].fpr.toFixed(2)}`
                : 'Illustrative'}
            </span>
          </div>

          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="mt-3 h-48 w-full"
            role="img"
            aria-label="Illustrative ROC curve comparing true positive rate versus false positive rate"
          >
            {[0, 0.5, 1].map((tick) => {
              const y = pad.top + (1 - tick) * plotH;
              const x = pad.left + tick * plotW;
              return (
                <g key={tick}>
                  <line
                    x1={pad.left}
                    y1={y}
                    x2={pad.left + plotW}
                    y2={y}
                    stroke="#D8D4C8"
                    strokeWidth="0.7"
                    strokeDasharray="3 3"
                  />
                  <text
                    x={pad.left - 6}
                    y={y + 3}
                    textAnchor="end"
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {tick.toFixed(1)}
                  </text>
                  <text
                    x={x}
                    y={height - 10}
                    textAnchor="middle"
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {tick.toFixed(1)}
                  </text>
                </g>
              );
            })}

            {/* Random Baseline */}
            <line
              x1={pad.left}
              y1={pad.top + plotH}
              x2={pad.left + plotW}
              y2={pad.top}
              stroke="#77766F"
              strokeDasharray="4 4"
              strokeWidth="1"
            />

            <polyline
              fill="none"
              stroke="#C65E3D"
              strokeWidth="2"
              points={rocPoints.map((p) => `${p.sx},${p.sy}`).join(' ')}
            />

            {rocPoints.map((p, idx) => (
              <g
                key={idx}
                onMouseEnter={() => setHoveredRoc(idx)}
                onMouseLeave={() => setHoveredRoc(null)}
                className="cursor-pointer"
              >
                <circle cx={p.sx} cy={p.sy} r="10" fill="transparent" />
                <circle
                  cx={p.sx}
                  cy={p.sy}
                  r={hoveredRoc === idx ? 4.2 : 2.8}
                  fill="#F3F1E8"
                  stroke="#C65E3D"
                  strokeWidth="1.8"
                />
              </g>
            ))}
          </svg>
        </div>

        {/* 3. Precision-Recall Curve */}
        <div className="border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8]">
          <div className="flex items-center justify-between border-b border-[#31322C] pb-3">
            <div>
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                Imbalance Sensitivity
              </span>
              <h3 className="mt-0.5 font-[var(--font-serif)] text-xl text-[#F3F1E8]">
                Precision–Recall Curve
              </h3>
            </div>
            <span className="font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
              {hoveredPr !== null
                ? `P ${prPoints[hoveredPr].precision.toFixed(2)} / R ${prPoints[hoveredPr].recall.toFixed(2)}`
                : 'Illustrative'}
            </span>
          </div>

          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="mt-3 h-48 w-full"
            role="img"
            aria-label="Illustrative precision-recall curve"
          >
            {[0, 0.5, 1].map((tick) => {
              const y = pad.top + (1 - tick) * plotH;
              const x = pad.left + tick * plotW;
              return (
                <g key={tick}>
                  <line
                    x1={pad.left}
                    y1={y}
                    x2={pad.left + plotW}
                    y2={y}
                    stroke="#31322C"
                    strokeWidth="0.8"
                    strokeDasharray="3 3"
                  />
                  <text
                    x={pad.left - 6}
                    y={y + 3}
                    textAnchor="end"
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {tick.toFixed(1)}
                  </text>
                  <text
                    x={x}
                    y={height - 10}
                    textAnchor="middle"
                    fill="#77766F"
                    fontSize="8.5"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {tick.toFixed(1)}
                  </text>
                </g>
              );
            })}

            <polyline
              fill="none"
              stroke="#72947B"
              strokeWidth="2"
              points={prPoints.map((p) => `${p.sx},${p.sy}`).join(' ')}
            />

            {prPoints.map((p, idx) => (
              <g
                key={idx}
                onMouseEnter={() => setHoveredPr(idx)}
                onMouseLeave={() => setHoveredPr(null)}
                className="cursor-pointer"
              >
                <circle cx={p.sx} cy={p.sy} r="10" fill="transparent" />
                <circle
                  cx={p.sx}
                  cy={p.sy}
                  r={hoveredPr === idx ? 4.2 : 2.8}
                  fill="#1B1C19"
                  stroke="#72947B"
                  strokeWidth="1.8"
                />
              </g>
            ))}
          </svg>
        </div>
      </div>
    </section>
  );
}
