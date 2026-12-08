import type {
  AnalyzeResponse,
  ExperimentalModelListResponse,
  ExperimentalPredictResponse,
  ExperimentalSchemaId,
  HistoryListResponse,
  PredictionResponse,
} from '../types/api';
import { requestJson } from './apiClient';

export function fetchExperimentalModels(): Promise<ExperimentalModelListResponse> {
  return requestJson<ExperimentalModelListResponse>('/api/v1/experimental/models');
}

export function predictExperimentalCommit(params: {
  repositoryId: string;
  commitSha?: string;
  experimentalModelId: string;
  featureSchemaVersion: ExperimentalSchemaId;
}): Promise<ExperimentalPredictResponse> {
  return requestJson<ExperimentalPredictResponse>('/api/v1/experimental/predict', {
    method: 'POST',
    body: JSON.stringify({
      repository_id: params.repositoryId,
      ...(params.commitSha ? { commit_sha: params.commitSha } : {}),
      experimental_model_id: params.experimentalModelId,
      feature_schema_version: params.featureSchemaVersion,
    }),
  });
}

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
