import { motion, useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  FileCode2,
  GitBranch,
  GitCommit,
  ShieldAlert,
} from 'lucide-react';
import { useState } from 'react';
import { PRODUCT_SHOWCASE_DATA } from '../../data/marketingData';
import { MotionReveal } from '../common/MotionReveal';
import { SectionMarker } from '../common/SectionMarker';
import { RiskScale } from '../visualizations/RiskScale';
import { ShapAttribution } from '../visualizations/ShapAttribution';

export function ProductShowcase() {
  const [selectedFileIndex, setSelectedFileIndex] = useState(0);
  const prefersReducedMotion = useReducedMotion();
  const data = PRODUCT_SHOWCASE_DATA;
  const activeFile = data.files[selectedFileIndex];

  const levelStyles = {
    High: {
      text: '#D95749',
      border: 'rgba(217, 87, 73, 0.45)',
      bg: 'rgba(217, 87, 73, 0.12)',
    },
    Medium: {
      text: '#D99442',
      border: 'rgba(217, 148, 66, 0.45)',
      bg: 'rgba(217, 148, 66, 0.12)',
    },
    Low: {
      text: '#72947B',
      border: 'rgba(114, 148, 123, 0.45)',
      bg: 'rgba(114, 148, 123, 0.12)',
    },
  };

  return (
    <section
      id="product"
      className="scroll-mt-16 border-b border-[#D8D4C8] bg-[#EAE7DC]/55 py-20 sm:py-24 lg:py-28"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-10">
        {/* Editorial Section Header */}
        <div className="grid grid-cols-1 gap-8 pb-12 lg:grid-cols-12 lg:items-end">
          <MotionReveal className="lg:col-span-7">
            <SectionMarker index="01" label="Product Showcase" />
            <h2 className="mt-5 font-[var(--font-serif)] text-[clamp(2.35rem,4.5vw,3.9rem)] leading-[1.02] tracking-[-0.018em] text-[#191A17]">
              Every code change leaves a{' '}
              <span className="italic text-[#C65E3D]">signal.</span>
            </h2>
          </MotionReveal>

          <MotionReveal delay={0.08} className="lg:col-span-5">
            <p className="text-[16px] leading-[1.68] text-[#77766F]">
              Go beyond the surface of a commit. Discover the hidden patterns,
              dependencies, and historical signals that reveal where software
              defects are most likely to emerge.
            </p>
          </MotionReveal>
        </div>

        {/* Large Interactive Application Preview */}
        <MotionReveal delay={0.12}>
          <div className="obsidian-grid-bg overflow-hidden rounded-[3px] border border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]">
            {/* Simulation Disclosure Header */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] bg-[#141512] px-5 py-3">
              <div className="flex flex-wrap items-center gap-3 font-[var(--font-mono-label)] text-[11px]">
                <span className="inline-flex items-center gap-2 text-[#F3F1E8]">
                  <span
                    className="h-2 w-2 rounded-full bg-[#C65E3D]"
                    aria-hidden="true"
                  />
                  <span>CODECHANGE WORKBENCH</span>
                </span>
                <span className="text-[#3D3E37]">/</span>
                <span className="text-[#A8A69E]">{data.repository}</span>
              </div>

              <div className="inline-flex items-center gap-2 border border-[#31322C] bg-[#20211D] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#D99442] uppercase">
                <span>Simulated Preview · Not a Live ML Prediction</span>
              </div>
            </div>

            {/* A. Repository Overview Strip */}
            <div className="grid grid-cols-2 divide-y divide-[#31322C] border-b border-[#31322C] sm:grid-cols-5 sm:divide-x sm:divide-y-0">
              <div className="p-4 sm:p-5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Repository
                </span>
                <span className="mt-1.5 block truncate font-[var(--font-mono-code)] text-[13px] font-medium text-[#F3F1E8]">
                  {data.repository}
                </span>
              </div>

              <div className="border-l border-[#31322C] p-4 sm:border-l-0 sm:p-5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Branch
                </span>
                <span className="mt-1.5 inline-flex items-center gap-1.5 font-[var(--font-mono-code)] text-[13px] text-[#F3F1E8]">
                  <GitBranch className="h-3.5 w-3.5 text-[#C65E3D]" />
                  {data.branch}
                </span>
              </div>

              <div className="p-4 sm:p-5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Latest Commit
                </span>
                <span className="mt-1.5 inline-flex items-center gap-1.5 font-[var(--font-mono-code)] text-[13px] text-[#F3F1E8]">
                  <GitCommit className="h-3.5 w-3.5 text-[#C65E3D]" />
                  {data.latestCommit}
                </span>
              </div>

              <div className="border-l border-[#31322C] p-4 sm:border-l-0 sm:p-5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                  Files Changed
                </span>
                <span className="mt-1.5 block font-[var(--font-serif)] text-2xl leading-none text-[#F3F1E8]">
                  {data.filesChanged}
                </span>
              </div>

              <div className="col-span-2 bg-[#232420] p-4 sm:col-span-1 sm:p-5">
                <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
                  Risk Score
                </span>
                <div className="mt-1 flex items-baseline gap-1">
                  <span className="font-[var(--font-serif)] text-3xl leading-none text-[#D95749]">
                    {data.riskScore}
                  </span>
                  <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                    /100
                  </span>
                </div>
              </div>
            </div>

            {/* Main Workbench Body */}
            <div className="grid grid-cols-1 lg:grid-cols-12">
              {/* Left Column: B. Risk Summary + C. Changed File List + D. Risk Distribution */}
              <div className="border-b border-[#31322C] lg:col-span-7 lg:border-r lg:border-b-0">
                {/* B. Risk Summary Banner */}
                <div className="grid grid-cols-1 gap-4 border-b border-[#31322C] bg-[#20211D]/70 p-5 sm:grid-cols-3">
                  <div>
                    <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                      Overall Risk
                    </span>
                    <span className="mt-1.5 inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[12px] font-medium text-[#D95749]">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      {data.overallRisk}
                    </span>
                  </div>

                  <div>
                    <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                      Risk Category
                    </span>
                    <span className="mt-1.5 block text-[14px] font-medium text-[#F3F1E8]">
                      {data.riskCategory}
                    </span>
                  </div>

                  <div>
                    <span className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
                      Suggested Action
                    </span>
                    <span className="mt-1.5 block text-[13.5px] font-medium text-[#D99442]">
                      {data.suggestedAction}
                    </span>
                  </div>
                </div>

                {/* Commit Metadata & Risk Distribution */}
                <div className="border-b border-[#31322C] px-5 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-[var(--font-mono-code)] text-[12px] text-[#D8D4C8]">
                      {data.commitMessage}
                    </p>
                    <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
                      author: {data.author}
                    </span>
                  </div>

                  {/* Risk Distribution Across 12 Changed Files */}
                  <div className="mt-4">
                    <div className="mb-1.5 flex items-center justify-between font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#A8A69E] uppercase">
                      <span>Commit Risk Distribution (12 Files)</span>
                      <span>3 High · 4 Medium · 5 Low</span>
                    </div>
                    <div
                      className="flex h-2 w-full overflow-hidden border border-[#31322C]"
                      role="img"
                      aria-label="Risk distribution across 12 files: 25% High, 33% Medium, 42% Low"
                    >
                      {data.riskDistribution.map((segment) => (
                        <div
                          key={segment.tier}
                          style={{
                            width: `${segment.percent}%`,
                            backgroundColor: segment.color,
                          }}
                          title={`${segment.tier}: ${segment.count} files`}
                        />
                      ))}
                    </div>
                  </div>
                </div>

                {/* C. Interactive Changed File List */}
                <div className="p-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
                      Changed Files — Select to Inspect
                    </span>
                    <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
                      4 prioritized of 12
                    </span>
                  </div>

                  <div className="space-y-2" role="listbox" aria-label="Changed files">
                    {data.files.map((file, idx) => {
                      const isSelected = idx === selectedFileIndex;
                      const badge = levelStyles[file.riskLevel];
                      return (
                        <button
                          key={file.path}
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          onClick={() => setSelectedFileIndex(idx)}
                          className={`flex w-full cursor-pointer flex-col gap-2.5 border p-3.5 text-left transition-colors duration-150 sm:flex-row sm:items-center sm:justify-between ${
                            isSelected
                              ? 'border-[#C65E3D] bg-[#242520]'
                              : 'border-[#31322C] bg-[#161714] hover:border-[#77766F]'
                          }`}
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-2">
                              <FileCode2
                                className="h-3.5 w-3.5 shrink-0"
                                style={{ color: badge.text }}
                              />
                              <span className="truncate font-[var(--font-mono-code)] text-[12.5px] font-medium text-[#F3F1E8]">
                                {file.path}
                              </span>
                            </div>
                            <p className="mt-1 truncate font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
                              {file.annotation}
                            </p>
                          </div>

                          <div className="flex items-center gap-3 sm:shrink-0">
                            {/* File-level Risk Bar */}
                            <div className="w-24">
                              <div className="mb-1 flex items-center justify-between font-[var(--font-mono-label)] text-[9.5px]">
                                <span className="text-[#77766F]">RISK</span>
                                <span style={{ color: badge.text }}>
                                  {file.riskScore}
                                </span>
                              </div>
                              <div className="h-1.5 w-full bg-[#2B2C27]">
                                <motion.div
                                  initial={prefersReducedMotion ? false : { width: 0 }}
                                  whileInView={{ width: `${file.riskScore}%` }}
                                  viewport={{ once: true, amount: 0.2 }}
                                  transition={{ duration: 0.5, delay: idx * 0.05 }}
                                  className="h-full"
                                  style={{ backgroundColor: badge.text }}
                                />
                              </div>
                            </div>

                            <span
                              className="w-16 border py-0.5 text-center font-[var(--font-mono-label)] text-[10px] tracking-[0.08em] uppercase"
                              style={{
                                color: badge.text,
                                borderColor: badge.border,
                                backgroundColor: badge.bg,
                              }}
                            >
                              {file.riskLevel}
                            </span>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Right Column: File Forensic Inspector + E. Technical Annotations */}
              <div className="flex flex-col justify-between bg-[#181916] lg:col-span-5">
                <div className="p-5 sm:p-6">
                  <div className="flex items-center justify-between border-b border-[#31322C] pb-3.5">
                    <div>
                      <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#C65E3D] uppercase">
                        Selected File Telemetry
                      </span>
                      <h3 className="mt-1 font-[var(--font-mono-code)] text-[14px] font-medium text-[#F3F1E8]">
                        {activeFile.path}
                      </h3>
                    </div>
                    <span className="font-[var(--font-mono-label)] text-[11px] text-[#A8A69E]">
                      {activeFile.linesChanged}
                    </span>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 border-b border-[#31322C] pb-4 font-[var(--font-mono-label)] text-[11px]">
                    <div className="border border-[#31322C] bg-[#1F201C] p-3">
                      <span className="block text-[9.5px] text-[#77766F] uppercase">
                        30d Churn
                      </span>
                      <span className="mt-1 block text-[#F3F1E8]">
                        {activeFile.churn30d}
                      </span>
                    </div>
                    <div className="border border-[#31322C] bg-[#1F201C] p-3">
                      <span className="block text-[9.5px] text-[#77766F] uppercase">
                        Complexity Delta
                      </span>
                      <span className="mt-1 block text-[#F3F1E8]">
                        {activeFile.complexityDelta}
                      </span>
                    </div>
                  </div>

                  <div className="mt-5">
                    <RiskScale
                      score={activeFile.riskScore}
                      label={`File Risk · ${activeFile.path}`}
                      compact
                      dark
                    />
                  </div>

                  <div className="mt-3 border-t border-[#31322C] pt-4">
                    <ShapAttribution
                      features={activeFile.topDrivers}
                      dark
                      title="Simulated SHAP Factors"
                    />
                  </div>
                </div>

                {/* E. Technical Annotations */}
                <div className="border-t border-[#31322C] bg-[#141512] p-5 sm:p-6">
                  <div className="mb-3 flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#A8A69E] uppercase">
                    <AlertTriangle className="h-3.5 w-3.5 text-[#D99442]" />
                    <span>Technical Annotations</span>
                  </div>

                  <div className="space-y-2.5">
                    {data.annotations.map((note) => {
                      const dotColor =
                        note.severity === 'danger'
                          ? '#D95749'
                          : note.severity === 'warning'
                            ? '#D99442'
                            : '#C65E3D';
                      return (
                        <div
                          key={note.code}
                          className="border border-[#2C2D28] bg-[#1B1C19] px-3.5 py-2.5"
                        >
                          <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[11px] font-medium text-[#F3F1E8]">
                            <span
                              className="h-1.5 w-1.5 shrink-0 rounded-full"
                              style={{ backgroundColor: dotColor }}
                              aria-hidden="true"
                            />
                            <span>{note.label}</span>
                          </div>
                          <p className="mt-1 pl-3.5 text-[12px] leading-relaxed text-[#A8A69E]">
                            {note.detail}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </MotionReveal>
      </div>
    </section>
  );
}
