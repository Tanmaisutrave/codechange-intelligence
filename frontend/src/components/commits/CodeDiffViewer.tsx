import { ChevronDown, ChevronRight, FileCode2 } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { CommitDiffFile } from '../../data/commitData';

interface CodeDiffViewerProps {
  files: CommitDiffFile[];
}

export function CodeDiffViewer({ files }: CodeDiffViewerProps) {
  const [collapsedPaths, setCollapsedPaths] = useState<Record<string, boolean>>({});

  const toggleFile = (path: string) => {
    setCollapsedPaths((prev) => ({
      ...prev,
      [path]: !prev[path],
    }));
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#77766F] uppercase">
          Code Diff Viewer ({files.length} file{files.length === 1 ? '' : 's'})
        </span>
        <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F]">
          Illustrative snippet
        </span>
      </div>

      {files.map((file) => {
        const isCollapsed = Boolean(collapsedPaths[file.path]);
        return (
          <div
            key={file.path}
            className="overflow-hidden border border-[#31322C] bg-[#1B1C19] text-[#F3F1E8]"
          >
            {/* File Header */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#31322C] bg-[#141512] px-3.5 py-2.5">
              <button
                type="button"
                onClick={() => toggleFile(file.path)}
                aria-expanded={!isCollapsed}
                className="flex min-w-0 cursor-pointer items-center gap-2 text-left hover:text-[#C65E3D]"
              >
                {isCollapsed ? (
                  <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[#A8A69E]" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[#A8A69E]" />
                )}
                <FileCode2 className="h-3.5 w-3.5 shrink-0 text-[#C65E3D]" />
                <span className="truncate font-[var(--font-mono-code)] text-[12px] font-medium">
                  {file.path}
                </span>
              </button>

              <div className="flex items-center gap-3 font-[var(--font-mono-label)] text-[10.5px]">
                <span className="border border-[#31322C] bg-[#232420] px-1.5 py-0.5 text-[9.5px] text-[#A8A69E] uppercase">
                  {file.status}
                </span>
                <span className="text-[#72947B]">+{file.additions}</span>
                <span className="text-[#D95749]">−{file.deletions}</span>
                <Link
                  to={`/app/files?file=${encodeURIComponent(file.path)}`}
                  className="text-[#C65E3D] hover:underline"
                >
                  File risk →
                </Link>
              </div>
            </div>

            {/* Diff Lines (Independent Horizontal Scroll) */}
            {!isCollapsed && (
              <div className="overflow-x-auto bg-[#161714] py-2 font-[var(--font-mono-code)] text-[11.5px] leading-[1.65]">
                {file.lines.map((line, idx) => {
                  const rowBg =
                    line.type === 'add'
                      ? 'bg-[#72947B]/14 text-[#DCE8DF]'
                      : line.type === 'remove'
                        ? 'bg-[#D95749]/15 text-[#F4C7C2]'
                        : 'text-[#A8A69E]';
                  const sign =
                    line.type === 'add' ? '+' : line.type === 'remove' ? '-' : ' ';
                  const signColor =
                    line.type === 'add'
                      ? 'text-[#72947B]'
                      : line.type === 'remove'
                        ? 'text-[#D95749]'
                        : 'text-[#5D5E57]';

                  return (
                    <div
                      key={`${file.path}-${idx}`}
                      className={`flex min-w-max items-center gap-3 px-3 py-0.5 ${rowBg}`}
                    >
                      <span className="w-7 shrink-0 select-none text-right text-[10px] text-[#66675F]">
                        {line.oldLine ?? ''}
                      </span>
                      <span className="w-7 shrink-0 select-none text-right text-[10px] text-[#66675F]">
                        {line.newLine ?? ''}
                      </span>
                      <span
                        className={`w-3 shrink-0 select-none font-semibold ${signColor}`}
                      >
                        {sign}
                      </span>
                      <span className="whitespace-pre">{line.code}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
