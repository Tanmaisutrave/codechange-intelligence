import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '../../components/app/PageHeader';
import { DemoDataNotice } from '../../components/dashboard/DemoDataNotice';
import { FileDetailPanel } from '../../components/files/FileDetailPanel';
import { FileRiskSummaryStrip } from '../../components/files/FileRiskSummaryStrip';
import { FileRiskTable } from '../../components/files/FileRiskTable';
import { DEMO_REPOSITORIES } from '../../data/appShellData';
import type { RiskTier } from '../../data/dashboardData';
import { DEMO_FILE_RISKS, type FileCategory } from '../../data/fileRiskData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';

export function FileRiskExplorerPage() {
  const { selectedRepo } = useWorkspaceContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const fileParam = searchParams.get('file');

  const clearFileParam = () => {
    if (fileParam) {
      setSearchParams({}, { replace: true });
    }
  };

  const [searchQuery, setSearchQuery] = useState('');
  const [tierFilter, setTierFilter] = useState<'All' | RiskTier>('All');
  const [typeFilter, setTypeFilter] = useState<'All' | FileCategory>('All');
  const [repoFilter, setRepoFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<'risk' | 'churn'>('risk');
  const [manualSelection, setManualSelection] = useState<{
    param: string | null;
    id: string;
  } | null>(null);

  const effectiveRepoFilter = fileParam ? 'all' : repoFilter;

  const filteredFiles = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const list = DEMO_FILE_RISKS.filter((file) => {
      if (effectiveRepoFilter !== 'all' && file.repoId !== effectiveRepoFilter) {
        return false;
      }
      if (tierFilter !== 'All' && file.riskTier !== tierFilter) return false;
      if (typeFilter !== 'All' && file.fileType !== typeFilter) return false;
      if (query) {
        const matches =
          file.fileName.toLowerCase().includes(query) ||
          file.filePath.toLowerCase().includes(query);
        if (!matches) return false;
      }
      return true;
    });

    return [...list].sort((a, b) =>
      sortBy === 'churn' ? b.churn30d - a.churn30d : b.riskScore - a.riskScore,
    );
  }, [effectiveRepoFilter, searchQuery, sortBy, tierFilter, typeFilter]);

  const paramMatchedId = useMemo(() => {
    if (!fileParam) return null;
    return (
      DEMO_FILE_RISKS.find(
        (f) =>
          f.filePath === fileParam ||
          f.fileName === fileParam ||
          f.id === fileParam,
      )?.id ?? null
    );
  }, [fileParam]);

  const activeFile = useMemo(() => {
    const preferredId =
      manualSelection && manualSelection.param === fileParam
        ? manualSelection.id
        : paramMatchedId;

    if (preferredId) {
      const found = filteredFiles.find((f) => f.id === preferredId);
      if (found) return found;
    }
    return filteredFiles[0] ?? null;
  }, [fileParam, filteredFiles, manualSelection, paramMatchedId]);

  return (
    <div className="space-y-8">
      <PageHeader
        index="03"
        label="File-Level Analysis"
        title="File Risk Explorer"
        description="Identify the files most likely to introduce defects."
        badge={
          <button
            type="button"
            onClick={() => {
              clearFileParam();
              setRepoFilter((prev) =>
                prev === selectedRepo.id ? 'all' : selectedRepo.id,
              );
            }}
            className="cursor-pointer border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase transition-colors hover:border-[#C65E3D]"
          >
            {effectiveRepoFilter === selectedRepo.id
              ? `Scoped: ${selectedRepo.name} (Show all)`
              : `Scope to ${selectedRepo.name}`}
          </button>
        }
      />

      <DemoDataNotice lastRefreshedLabel="Illustrative file risk telemetry" />

      <FileRiskSummaryStrip files={filteredFiles} />

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <FileRiskTable
            files={filteredFiles}
            selectedFileId={activeFile?.id ?? ''}
            onSelectFile={(id) => setManualSelection({ param: fileParam, id })}
            searchQuery={searchQuery}
            onChangeSearch={setSearchQuery}
            tierFilter={tierFilter}
            onChangeTierFilter={setTierFilter}
            typeFilter={typeFilter}
            onChangeTypeFilter={setTypeFilter}
            sortBy={sortBy}
            onChangeSortBy={setSortBy}
            repoFilter={effectiveRepoFilter}
            onChangeRepoFilter={(value) => {
              clearFileParam();
              setRepoFilter(value);
            }}
            repoOptions={DEMO_REPOSITORIES.map((r) => ({
              id: r.id,
              name: r.name,
            }))}
          />
        </div>

        <div className="xl:col-span-5">
          <FileDetailPanel file={activeFile} />
        </div>
      </div>
    </div>
  );
}
