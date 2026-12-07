import { useOutletContext } from 'react-router-dom';
import type { DemoRepository } from '../data/appShellData';
import type { RepositorySummaryItem } from '../types/api';

export interface WorkspaceOutletContext {
  selectedRepo: DemoRepository;
  setSelectedRepo: (repo: DemoRepository) => void;
  backendRepositories: RepositorySummaryItem[];
  reposLoading: boolean;
  reposError: unknown;
  refreshRepositories: () => void;
}

export function useWorkspaceContext() {
  return useOutletContext<WorkspaceOutletContext>();
}
