import type { RepositoryScanRecord } from '../../data/repositoryData';

interface RecentScansPanelProps {
  scans: RepositoryScanRecord[];
}

export function RecentScansPanel({ scans }: RecentScansPanelProps) {
  return (
    <section
      aria-label="Recent repository scans"
      className="border border-[#D8D4C8] bg-[#F3F1E8]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D4C8] p-5 sm:px-6">
        <div>
          <span className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#77766F] uppercase">
            Scan Ledger
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Recent Scans
          </h2>
        </div>

        <span className="font-[var(--font-mono-label)] text-[10.5px] text-[#77766F] uppercase">
          Simulated History
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-left">
          <thead>
            <tr className="border-b border-[#D8D4C8] bg-[#EAE7DC]/50 font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#77766F] uppercase">
              <th className="px-5 py-3 font-medium">Repository</th>
              <th className="px-4 py-3 font-medium">Branch</th>
              <th className="px-4 py-3 font-medium">Date</th>
              <th className="px-4 py-3 font-medium">Files Analyzed</th>
              <th className="px-4 py-3 font-medium">Risk Score</th>
              <th className="px-5 py-3 text-right font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D4C8] text-[13px]">
            {scans.map((scan) => {
              const scoreColor =
                scan.riskScore >= 70
                  ? '#D95749'
                  : scan.riskScore >= 40
                    ? '#D99442'
                    : '#72947B';
              const isFlagged = scan.status.includes('Flagged');

              return (
                <tr key={scan.id} className="hover:bg-[#EAE7DC]/30">
                  <td className="px-5 py-3 font-[var(--font-mono-code)] text-[12px] font-medium text-[#191A17]">
                    {scan.repositoryName}
                  </td>
                  <td className="px-4 py-3 font-[var(--font-mono-code)] text-[11.5px] text-[#77766F]">
                    {scan.branch}
                  </td>
                  <td className="px-4 py-3 font-[var(--font-mono-label)] text-[11.5px] text-[#77766F]">
                    {scan.date}
                  </td>
                  <td className="px-4 py-3 font-[var(--font-mono-label)] text-[11.5px] text-[#191A17]">
                    {scan.filesAnalyzed}
                  </td>
                  <td
                    className="px-4 py-3 font-[var(--font-mono-label)] text-[12px] font-medium"
                    style={{ color: scoreColor }}
                  >
                    {scan.riskScore}/100
                  </td>
                  <td className="px-5 py-3 text-right">
                    <span
                      className={`inline-block border px-2 py-0.5 font-[var(--font-mono-label)] text-[10px] uppercase ${
                        isFlagged
                          ? 'border-[#D95749]/40 bg-[#D95749]/10 text-[#D95749]'
                          : 'border-[#72947B]/40 bg-[#72947B]/10 text-[#72947B]'
                      }`}
                    >
                      {scan.status}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
