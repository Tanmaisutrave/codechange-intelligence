import type { HealthResponse, StatusResponse } from '../types/api';
import { requestJson } from './apiClient';

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/v1/health');
}

export function fetchStatus(): Promise<StatusResponse> {
  return requestJson<StatusResponse>('/api/v1/status');
}
