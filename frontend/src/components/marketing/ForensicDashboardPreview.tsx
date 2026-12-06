import { motion, useReducedMotion } from 'framer-motion';
import { GitCommit, GitPullRequest, Layers, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { ILLUSTRATIVE_COMMITS } from '../../data/landingData';

export function ForensicDashboardPreview() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const prefersReducedMotion = useReducedMotion();
  const commit = ILLUSTRATIVE_COMMITS[selectedIndex];

  const riskColor =
    commit.riskScore >= 75
      ? '#D95749'
      : commit.riskScore >= 45
        ? '#D99442'
        : '#72947B';

  const nodeColorMap = {
    'high-risk': '#D95749',
    elevated: '#D99442',
    nominal: '#72947B',
  };

  return (
    <div id="hero-preview" className="relative w-full py-3 lg:py-6">
      {/* Subtle blueprint grid backdrop behind the composition */}
      <div
        aria-hidden="true"
        className="forensic-grid-bg pointer-events-none absolute -inset-x-2 -inset-y-2 border border-[#D8D4C8]/70 opacity-65 sm:-inset-x-4 sm:-inset-y-3"
      />

      {/* Connector SVG paths from floating annotations to the dark dashboard (desktop) */}
      <svg
        aria-hidden="true"
        viewBox="0 0 640 520"
        className="pointer-events-none absolute inset-0 hidden h-full w-full lg:block"
        preserveAspectRatio="none"
      >
        <path
          d="M 110 18 L 110 52 L 145 52"
          fill="none"
          stroke="#C65E3D"
          strokeWidth="1"
          strokeDasharray="3 3"
        />
        <circle cx="145" cy="52" r="2.5" fill="#C65E3D" />
        <path
          d="M 555 486 L 555 454 L 510 454"
          fill="none"
          stroke="#77766F"
          strokeWidth="1"
          strokeDasharray="3 3"
        />
        <circle cx="510" cy="454" r="2.5" fill="#77766F" />
      </svg>

      {/* Top floating commit metadata badge */}
      <motion.div
        initial={prefersReducedMotion ? false : { opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2 }}
        className="relative z-10 mb-3 flex flex-wrap items-center justify-between gap-2 lg:mb-2 lg:px-2"
      >
        <div className="inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#191A17] uppercase">
          <span className="h-1.5 w-1.5 rounded-full bg-[#C65E3D]" aria-hidden="true" />
          <span>Commit {commit.shortHash}</span>
          <span className="text-[#D8D4C8]">|</span>
          <span className="text-[#77766F]">{commit.locDelta}</span>
        </div>

        <div className="inline-flex items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
          <span>Illustrative Sample</span>
        </div>
      </motion.div>

      {/* Main Dark Engineering Dashboard Surface */}
      <motion.div
        initial={prefersReducedMotion ? false : { opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
        className="obsidian-grid-bg relative z-10 overflow-hidden rounded-[3px] border border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]"
      >
        {/* Top Engineering Chrome */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#31322C] bg-[#161714] px-4 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <GitPullRequest className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />
            <span className="truncate font-[var(--font-mono-label)] text-[11px] font-medium text-[#F3F1E8]">
              {commit.repo}
            </span>
            <span className="hidden rounded-[2px] border border-[#31322C] bg-[#232420] px-1.5 py-0.5 font-[var(--font-mono-label)] text-[10px] text-[#A8A69E] sm:inline-block">
              {commit.branch}
            </span>
          </div>

          {/* Interactive Sample Switcher */}
          <div
            role="tablist"
            aria-label="Select illustrative commit"
            className="flex items-center gap-1 rounded-[2px] border border-[#31322C] bg-[#1B1C19] p-0.5"
          >
            {ILLUSTRATIVE_COMMITS.map((item, idx) => {
              const active = idx === selectedIndex;
              return (
                <button
                  key={item.id}
                  role="tab"
                  aria-selected={active}
                  type="button"
                  onClick={() => setSelectedIndex(idx)}
                  className={`cursor-pointer px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] transition-colors ${
                    active
                      ? 'bg-[#C65E3D] text-[#F3F1E8]'
                      : 'text-[#A8A69E] hover:text-[#F3F1E8]'
                  }`}
                >
                  {item.shortHash}
                </button>
              );
            })}
          </div>
        </div>

        {/* Repository & Risk Summary Row */}
        <div className="grid grid-cols-1 border-b border-[#31322C] sm:grid-cols-12">
          {/* File & Commit Meta */}
          <div className="border-b border-[#31322C] p-4 sm:col-span-7 sm:border-r sm:border-b-0">
            <div className="flex items-center gap-2 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
              <GitCommit className="h-3 w-3 text-[#C65E3D]" />
              <span>Changed Module</span>
            </div>
            <p className="mt-1.5 truncate font-[var(--font-mono-code)] text-[12px] font-medium text-[#F3F1E8]">
              {commit.filePath}
            </p>
            <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 font-[var(--font-mono-label)] text-[10.5px] text-[#A8A69E]">
              <span>Author: {commit.author}</span>
              <span>{commit.complexityDelta}</span>
            </div>
          </div>

          {/* Risk Score Visualization */}
          <div className="bg-[#20211D] p-4 sm:col-span-5">
            <div className="flex items-center justify-between">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
                Defect Risk
              </span>
              <span
                className="border px-1.5 py-0.5 font-[var(--font-mono-label)] text-[9.5px] tracking-[0.12em]"
                style={{
                  borderColor: `${riskColor}66`,
                  color: riskColor,
                  backgroundColor: `${riskColor}14`,
                }}
              >
                {commit.riskTier}
              </span>
            </div>

            <div className="mt-2 flex items-baseline justify-between gap-2">
              <div className="flex items-baseline gap-1">
                <span
                  className="font-[var(--font-serif)] text-4xl leading-none"
                  style={{ color: riskColor }}
                >
                  {commit.riskScore}
                </span>
                <span className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                  / 100
                </span>
              </div>
              <span className="font-[var(--font-mono-label)] text-[10px] text-[#A8A69E]">
                {commit.confidence}
              </span>
            </div>

            {/* Segmented Risk Bar */}
            <div
              className="mt-2.5 h-1.5 w-full overflow-hidden bg-[#2E2F2A]"
              aria-hidden="true"
            >
              <motion.div
                key={commit.id}
                initial={{ width: 0 }}
                animate={{ width: `${commit.riskScore}%` }}
                transition={{ duration: prefersReducedMotion ? 0 : 0.45, ease: 'easeOut' }}
                className="h-full"
                style={{ backgroundColor: riskColor }}
              />
            </div>
          </div>
        </div>

        {/* Code Change Diff Preview */}
        <div className="border-b border-[#31322C] bg-[#161714]/80 px-4 py-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
              Diff Inspection
            </span>
            <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
              AST + Token Delta
            </span>
          </div>
          <div className="overflow-x-auto font-[var(--font-mono-code)] text-[11px] leading-[1.6]">
            {commit.diff.map((line) => {
              const rowStyle =
                line.type === 'add'
                  ? 'bg-[#72947B]/12 text-[#D5E2D8]'
                  : line.type === 'remove'
                    ? 'bg-[#D95749]/14 text-[#F2BEB8]'
                    : 'text-[#A8A69E]';
              const prefix =
                line.type === 'add' ? '+' : line.type === 'remove' ? '-' : ' ';
              const prefixColor =
                line.type === 'add'
                  ? 'text-[#72947B]'
                  : line.type === 'remove'
                    ? 'text-[#D95749]'
                    : 'text-[#5C5D56]';

              return (
                <div
                  key={`${commit.id}-${line.lineNum}`}
                  className={`flex min-w-max items-center gap-3 px-2 py-0.5 ${rowStyle}`}
                >
                  <span className="w-7 shrink-0 select-none text-right text-[10px] text-[#66675F]">
                    {line.lineNum}
                  </span>
                  <span className={`w-3 shrink-0 select-none font-medium ${prefixColor}`}>
                    {prefix}
                  </span>
                  <span className="whitespace-pre">{line.content}</span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Bottom Split: SHAP Explanation Panel + Connected Technical Nodes */}
        <div className="grid grid-cols-1 sm:grid-cols-12">
          {/* SHAP Attribution Panel */}
          <div className="border-b border-[#31322C] p-4 sm:col-span-6 sm:border-r sm:border-b-0">
            <div className="flex items-center justify-between">
              <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
                SHAP Attribution
              </span>
              <span className="font-[var(--font-mono-label)] text-[9.5px] text-[#C65E3D]">
                TreeExplainer
              </span>
            </div>

            <div className="mt-3 space-y-2.5">
              {commit.shap.map((item) => {
                const isPositive = item.impact >= 0;
                const widthPercent = Math.min(Math.abs(item.impact) * 260, 100);
                return (
                  <div key={item.feature}>
                    <div className="flex items-center justify-between gap-2 font-[var(--font-mono-label)] text-[10px]">
                      <span className="truncate text-[#E4E1D6]">{item.feature}</span>
                      <span
                        className="shrink-0"
                        style={{ color: isPositive ? '#D99442' : '#72947B' }}
                      >
                        {isPositive ? `+${item.impact.toFixed(2)}` : item.impact.toFixed(2)}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center gap-2">
                      <div className="h-1 flex-1 bg-[#2B2C27]">
                        <div
                          className="h-full transition-all duration-300"
                          style={{
                            width: `${widthPercent}%`,
                            backgroundColor: isPositive ? '#C65E3D' : '#72947B',
                          }}
                        />
                      </div>
                      <span className="w-16 shrink-0 text-right font-[var(--font-mono-label)] text-[9px] text-[#77766F]">
                        {item.value}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Connected Dependency Graph */}
          <div className="bg-[#181916] p-4 sm:col-span-6">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#A8A69E] uppercase">
                <Layers className="h-3 w-3 text-[#C65E3D]" />
                <span>Dependency Graph</span>
              </span>
              <span className="font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                Blast Radius
              </span>
            </div>

            <div className="mt-2.5 rounded-[2px] border border-[#2C2D28] bg-[#141512] p-2">
              <svg
                viewBox="0 0 308 104"
                className="h-24 w-full"
                role="img"
                aria-label="Module dependency blast radius graph"
              >
                {commit.edges.map((edge) => {
                  const fromNode = commit.nodes.find((n) => n.id === edge.from);
                  const toNode = commit.nodes.find((n) => n.id === edge.to);
                  if (!fromNode || !toNode) return null;
                  return (
                    <line
                      key={`${edge.from}-${edge.to}`}
                      x1={fromNode.x}
                      y1={fromNode.y}
                      x2={toNode.x}
                      y2={toNode.y}
                      stroke={edge.highlighted ? '#C65E3D' : '#3C3D36'}
                      strokeWidth={edge.highlighted ? '1.4' : '1'}
                      strokeDasharray={edge.highlighted ? undefined : '3 3'}
                    />
                  );
                })}

                {commit.nodes.map((node) => {
                  const fill = nodeColorMap[node.status];
                  return (
                    <g key={node.id}>
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r="5.5"
                        fill="#1B1C19"
                        stroke={fill}
                        strokeWidth="1.6"
                      />
                      <circle cx={node.x} cy={node.y} r="2" fill={fill} />
                      <text
                        x={node.x}
                        y={node.y + 16}
                        textAnchor="middle"
                        fill="#D8D4C8"
                        fontSize="8"
                        fontFamily="IBM Plex Mono, monospace"
                      >
                        {node.file.replace('.ts', '')}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            {/* Actionable Verification Callout */}
            <div className="mt-2.5 flex items-start gap-2 border-t border-[#2C2D28] pt-2.5">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D99442]" />
              <p className="text-[11px] leading-snug text-[#D8D4C8]">
                {commit.recommendation}
              </p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Bottom floating metadata strip */}
      <motion.div
        initial={prefersReducedMotion ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.28 }}
        className="relative z-10 mt-3 flex flex-wrap items-center justify-between gap-2 lg:mt-2 lg:px-2"
      >
        <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F]">
          {commit.timestamp}
        </span>
        <span className="border border-[#D8D4C8] bg-[#F3F1E8] px-2.5 py-1 font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#191A17] uppercase">
          TreeSHAP + Graph Coupling · v0.1 Preview
        </span>
      </motion.div>
    </div>
  );
}
