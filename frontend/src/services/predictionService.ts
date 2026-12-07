import type {
  AnalyzeResponse,
  HistoryListResponse,
  PredictionResponse,
} from '../types/api';
import { requestJson } from './apiClient';

export function predictCommit(
  repositoryId: string,
  commitSha: string,
  recordHistory = true,
): Promise<PredictionResponse> {
  return requestJson<PredictionResponse>('/api/v1/predict', {
    method: 'POST',
    body: JSON.stringify({
      repository_id: repositoryId,
      commit_sha: commitSha,
      record_history: recordHistory,
    }),
  });
}

export function analyzeCommit(
  repositoryId: string,
  commitSha?: string,
): Promise<AnalyzeResponse> {
  return requestJson<AnalyzeResponse>('/api/v1/analyze', {
    method: 'POST',
    body: JSON.stringify({
      repository_id: repositoryId,
      ...(commitSha ? { commit_sha: commitSha } : {}),
    }),
  });
}

export function fetchHistory(
  repositoryId?: string,
  limit = 100,
): Promise<HistoryListResponse> {
  const params = new URLSearchParams();
  if (repositoryId) params.set('repository_id', repositoryId);
  params.set('limit', String(limit));
  return requestJson<HistoryListResponse>(`/api/v1/history?${params.toString()}`);
}
