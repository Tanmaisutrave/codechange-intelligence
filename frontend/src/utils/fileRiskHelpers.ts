import type { FileRiskCategory, FileRiskItem } from '../types/api';

export const FILE_RISK_CATEGORY_COLORS: Record<
  FileRiskCategory,
  { light: string; dark: string; label: string }
> = {
  HIGH: { light: '#D95749', dark: '#F07A6E', label: 'High Risk' },
  MEDIUM: { light: '#B8761E', dark: '#D99442', label: 'Medium Risk' },
  LOW: { light: '#4B6B54', dark: '#72947B', label: 'Low Risk' },
  UNAVAILABLE: { light: '#77766F', dark: '#A8A69E', label: 'Unavailable' },
};

export function pickDefaultRiskCategory(counts: {
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
}): 'ALL' | FileRiskCategory {
  if (counts.high_risk_count > 0) return 'HIGH';
  if (counts.medium_risk_count > 0) return 'MEDIUM';
  if (counts.low_risk_count > 0) return 'LOW';
  return 'ALL';
}

export function deriveEvidenceBasedTestingNotes(file: FileRiskItem): string[] {
  if (file.risk_category === 'UNAVAILABLE' || file.risk_score === null) {
    return [];
  }

  const m = file.metrics;
  const notes: string[] = [];

  if (m.in_circular_dependency) {
    notes.push(
      `Trace circular dependency interactions (${m.incoming_dependencies ?? 0} incoming / ${m.outgoing_dependencies ?? 0} outgoing links) to prevent coupled regressions.`,
    );
  }
  if ((m.incoming_dependencies ?? 0) >= 3) {
    notes.push(
      `Verify downstream integration across ${m.incoming_dependencies} importing module(s) before merging changes.`,
    );
  }
  if ((m.cyclomatic_complexity ?? 0) >= 15 || (m.max_nesting_depth ?? 0) >= 5) {
    notes.push(
      `Add branch coverage for elevated structural complexity (cyclomatic complexity ${m.cyclomatic_complexity ?? '—'}, max nesting depth ${m.max_nesting_depth ?? '—'}).`,
    );
  }
  if ((m.recent_commits_30d ?? 0) >= 3 || (m.commit_count ?? 0) >= 10) {
    notes.push(
      `Target regression tests around active change hotspots (${m.commit_count ?? 0} historical commit(s), ${m.total_churn ?? 0} lines churned).`,
    );
  }

  return notes;
}
