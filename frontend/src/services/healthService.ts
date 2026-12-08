import type { HealthResponse, ReadinessResponse, StatusResponse } from '../types/api';
import { requestJson } from './apiClient';

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/v1/health');
}

export function fetchReadiness(): Promise<ReadinessResponse> {
  return requestJson<ReadinessResponse>('/api/v1/ready');
}

export function fetchStatus(): Promise<StatusResponse> {
  return requestJson<StatusResponse>('/api/v1/status');
}
