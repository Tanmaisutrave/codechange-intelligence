import type {
  CreateRepositoryRequest,
  RepositoryCommitsResponse,
  RepositoryCreateResponse,
  RepositoryListResponse,
  RepositoryStatusResponse,
  RepositorySummaryItem,
} from '../types/api';
import { requestJson } from './apiClient';

const OWNER_REPO_SEGMENT_RE = /^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,62}[A-Za-z0-9])?$/;

export function validateGitHubHttpsUrl(rawUrl: string): string | null {
  const clean = rawUrl.trim();
  if (!clean) {
    return 'Enter a GitHub HTTPS repository URL (e.g. https://github.com/pallets/itsdangerous).';
  }
  if (clean.startsWith('-') || /\s/.test(clean)) {
    return 'Repository URL cannot contain whitespace or start with "-".';
  }
  let parsed: URL;
  try {
    parsed = new URL(clean);
  } catch {
    return 'Enter a valid HTTPS URL such as https://github.com/owner/repository.';
  }
  if (parsed.protocol !== 'https:') {
    return 'Only HTTPS repository URLs are permitted.';
  }
  if (parsed.username || parsed.password) {
    return 'Embedded credentials inside repository URLs are disallowed.';
  }
  if (parsed.hostname.toLowerCase() !== 'github.com') {
    return 'Only public https://github.com/<owner>/<repo> URLs are supported.';
  }
  if (parsed.search || parsed.hash) {
    return 'Repository URL must not include query parameters or fragments.';
  }
  const segments = parsed.pathname.split('/').filter(Boolean);
  if (segments.length !== 2) {
    return 'URL must match https://github.com/<owner>/<repository>.';
  }
  const owner = segments[0];
  const repo = segments[1].replace(/\.git$/i, '');
  if (
    !OWNER_REPO_SEGMENT_RE.test(owner) ||
    !OWNER_REPO_SEGMENT_RE.test(repo) ||
    owner.includes('..') ||
    repo.includes('..')
  ) {
    return 'Repository owner or name contains invalid characters.';
  }
  return null;
}

export function fetchRepositories(): Promise<RepositoryListResponse> {
  return requestJson<RepositoryListResponse>('/api/v1/repositories');
}

export function createRepository(
  payload: CreateRepositoryRequest,
): Promise<RepositoryCreateResponse> {
  return requestJson<RepositoryCreateResponse>('/api/v1/repositories', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchRepositoryDetail(
  repositoryId: string,
): Promise<RepositorySummaryItem> {
  return requestJson<RepositorySummaryItem>(
    `/api/v1/repositories/${encodeURIComponent(repositoryId)}`,
  );
}

export function fetchRepositoryStatus(
  repositoryId: string,
): Promise<RepositoryStatusResponse> {
  return requestJson<RepositoryStatusResponse>(
    `/api/v1/repositories/${encodeURIComponent(repositoryId)}/status`,
  );
}

export function reindexRepository(
  repositoryId: string,
): Promise<RepositoryStatusResponse> {
  return requestJson<RepositoryStatusResponse>(
    `/api/v1/repositories/${encodeURIComponent(repositoryId)}/index`,
    { method: 'POST' },
  );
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
