import type {
  AnalyzeResponse,
  ExperimentalModelListResponse,
  ExperimentalPredictResponse,
  ExperimentalSchemaId,
  HistoryListResponse,
  HistoryQueryParams,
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
  params?: HistoryQueryParams,
): Promise<HistoryListResponse>;
export function fetchHistory(
  repositoryId?: string,
  limit?: number,
): Promise<HistoryListResponse>;
export function fetchHistory(
  repositoryIdOrParams?: string | HistoryQueryParams,
  limit = 100,
): Promise<HistoryListResponse> {
  const params = new URLSearchParams();

  if (typeof repositoryIdOrParams === 'object' && repositoryIdOrParams !== null) {
    const q = repositoryIdOrParams;
    if (q.repositoryId) params.set('repository_id', q.repositoryId);
    if (q.search && q.search.trim()) params.set('search', q.search.trim());
    if (q.riskTier) params.set('risk_tier', q.riskTier);
    if (q.modelName) params.set('model_name', q.modelName);
    if (q.analysisSource) params.set('analysis_source', q.analysisSource);
    if (q.predictionStatus) params.set('prediction_status', q.predictionStatus);
    if (q.dateFrom) params.set('date_from', q.dateFrom);
    if (q.dateTo) params.set('date_to', q.dateTo);
    if (q.sortBy) params.set('sort_by', q.sortBy);
    if (q.sortOrder) params.set('sort_order', q.sortOrder);
    if (q.page !== undefined) params.set('page', String(q.page));
    if (q.pageSize !== undefined) params.set('page_size', String(q.pageSize));
    if (q.limit !== undefined) params.set('limit', String(q.limit));
    if (q.offset !== undefined) params.set('offset', String(q.offset));
  } else {
    if (repositoryIdOrParams) params.set('repository_id', repositoryIdOrParams);
    params.set('limit', String(limit));
  }

  const query = params.toString();
  return requestJson<HistoryListResponse>(
    query ? `/api/v1/history?${query}` : '/api/v1/history',
  );
}
