import { ChevronLeft, ChevronRight } from 'lucide-react';

interface HistoryPaginationProps {
  page: number;
  pageSize: number;
  totalPages: number;
  totalCount: number;
  hasPreviousPage: boolean;
  hasNextPage: boolean;
  onChangePage: (nextPage: number) => void;
  onChangePageSize: (nextSize: number) => void;
}

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

export function HistoryPagination({
  page,
  pageSize,
  totalPages,
  totalCount,
  hasPreviousPage,
  hasNextPage,
  onChangePage,
  onChangePageSize,
}: HistoryPaginationProps) {
  const safeTotalPages = Math.max(1, totalPages);
  const startRecord = totalCount === 0 ? 0 : (page - 1) * pageSize + 1;
  const endRecord = Math.min(totalCount, page * pageSize);

  return (
    <nav
      aria-label="Analysis history pagination"
      className="flex flex-wrap items-center justify-between gap-3 border border-[#D8D4C8] bg-[#F3F1E8] px-4 py-3 sm:px-5"
    >
      <div className="font-[var(--font-mono-label)] text-[11px] text-[#56554E]">
        <span>
          Page {page} of {totalPages === 0 ? 1 : safeTotalPages} · Showing{' '}
          {startRecord}–{endRecord} of {totalCount} total record(s)
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <label className="inline-flex items-center gap-1.5 font-[var(--font-mono-label)] text-[10.5px] text-[#77766F]">
          <span>Rows</span>
          <select
            value={pageSize}
            onChange={(e) => onChangePageSize(Number(e.target.value))}
            aria-label="Records per page"
            className="cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/60 px-2 py-1 font-[var(--font-mono-label)] text-[11px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
          >
            {PAGE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size} / page
              </option>
            ))}
          </select>
        </label>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onChangePage(Math.max(1, page - 1))}
            disabled={!hasPreviousPage || page <= 1}
            className="inline-flex cursor-pointer items-center gap-1 border border-[#D8D4C8] bg-[#EAE7DC]/60 px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase hover:border-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-45"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            <span>Previous</span>
          </button>

          <button
            type="button"
            onClick={() => onChangePage(page + 1)}
            disabled={!hasNextPage || page >= safeTotalPages}
            className="inline-flex cursor-pointer items-center gap-1 border border-[#D8D4C8] bg-[#EAE7DC]/60 px-2.5 py-1 font-[var(--font-mono-label)] text-[10.5px] text-[#191A17] uppercase hover:border-[#C65E3D] disabled:cursor-not-allowed disabled:opacity-45"
          >
            <span>Next</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </nav>
  );
}
