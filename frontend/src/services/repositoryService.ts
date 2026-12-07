import type {
  RepositoryCommitsResponse,
  RepositoryListResponse,
} from '../types/api';
import { requestJson } from './apiClient';

export function fetchRepositories(): Promise<RepositoryListResponse> {
  return requestJson<RepositoryListResponse>('/api/v1/repositories');
}

export function fetchRepositoryCommits(
  repositoryId: string,
  options: { search?: string; limit?: number; offset?: number } = {},
): Promise<RepositoryCommitsResponse> {
  const params = new URLSearchParams();
  if (options.search) params.set('search', options.search);
  if (options.limit !== undefined) params.set('limit', String(options.limit));
  if (options.offset !== undefined) params.set('offset', String(options.offset));
  const qs = params.toString();
  return requestJson<RepositoryCommitsResponse>(
    `/api/v1/repositories/${encodeURIComponent(repositoryId)}/commits${qs ? `?${qs}` : ''}`,
  );
}
