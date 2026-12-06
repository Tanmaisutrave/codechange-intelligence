import { useOutletContext } from 'react-router-dom';
import type { DemoRepository } from '../data/appShellData';

export interface WorkspaceOutletContext {
  selectedRepo: DemoRepository;
  setSelectedRepo: (repo: DemoRepository) => void;
}

export function useWorkspaceContext() {
  return useOutletContext<WorkspaceOutletContext>();
}
