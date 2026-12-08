import type {
  CommitExplanationResponse,
  CrossLanguageEvaluationResponse,
  CrossRepoEvaluationResponse,
  MetricsOverviewResponse,
} from '../types/api';
import { requestJson } from './apiClient';

export function fetchModelMetrics(): Promise<MetricsOverviewResponse> {
  return requestJson<MetricsOverviewResponse>('/api/v1/metrics');
}

export function fetchCrossRepoEvaluation(): Promise<CrossRepoEvaluationResponse> {
  return requestJson<CrossRepoEvaluationResponse>('/api/v1/metrics/cross-repository');
}

export function fetchCrossLanguageEvaluation(): Promise<CrossLanguageEvaluationResponse> {
  return requestJson<CrossLanguageEvaluationResponse>('/api/v1/metrics/cross-language');
}

export function fetchCommitExplanation(
  commitSha: string,
  repositoryId = 'fastapi',
): Promise<CommitExplanationResponse> {
  const params = new URLSearchParams({ repo_id: repositoryId });
  return requestJson<CommitExplanationResponse>(
    `/api/v1/explanations/${encodeURIComponent(commitSha)}?${params.toString()}`,
  );
}
