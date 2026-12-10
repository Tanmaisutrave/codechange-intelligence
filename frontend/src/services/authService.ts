import { getApiBaseUrl, requestJson } from './apiClient';

export interface GitHubProfile {
  id: number | null;
  login: string | null;
  name: string | null;
  avatar_url: string | null;
  html_url: string | null;
  bio: string | null;
}

export interface AuthMeResponse {
  authenticated: boolean;
  user: GitHubProfile | null;
  error: {
    code: string;
    message: string;
  } | null;
}

export async function fetchCurrentUser(): Promise<AuthMeResponse> {
  return requestJson<AuthMeResponse>('/api/v1/auth/github/me');
}

export async function logoutGitHub(): Promise<{ authenticated: boolean; message: string }> {
  return requestJson('/api/v1/auth/github/logout', { method: 'POST' });
}

export function startGitHubLogin(): void {
  window.location.assign(`${getApiBaseUrl()}/api/v1/auth/github/login`);
}
