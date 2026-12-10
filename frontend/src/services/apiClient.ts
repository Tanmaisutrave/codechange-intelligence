export type ApiErrorKind =
  | 'network'
  | 'timeout'
  | 'validation'
  | 'not_found'
  | 'unavailable'
  | 'server';

export class ApiClientError extends Error {
  readonly kind: ApiErrorKind;
  readonly code: string;
  readonly status?: number;

  constructor(
    message: string,
    options: { kind: ApiErrorKind; code: string; status?: number },
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.kind = options.kind;
    this.code = options.code;
    this.status = options.status;
  }
}

const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000';

function getApiApiKey(): string | undefined {
  const configured = import.meta.env.VITE_API_KEY;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim();
  }
  return undefined;
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    const trimmed = configured.trim();
    if (trimmed === '/' || trimmed === 'same-origin') {
      return '';
    }
    let parsed: URL;
    try {
      parsed = new URL(trimmed);
    } catch {
      throw new ApiClientError(
        'Invalid VITE_API_BASE_URL configuration. Expected an http(s) URL or "/" for same-origin proxy.',
        { kind: 'validation', code: 'invalid_api_config' },
      );
    }
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      throw new ApiClientError(
        `Unsupported API URL scheme "${parsed.protocol}". Only http: and https: are allowed.`,
        { kind: 'validation', code: 'invalid_api_config' },
      );
    }
    return trimmed.replace(/\/+$/, '');
  }
  return DEFAULT_API_BASE_URL;
}

interface BackendErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
  };
}

function classifyHttpStatus(status: number): ApiErrorKind {
  if (status === 400 || status === 413 || status === 422) return 'validation';
  if (status === 404) return 'not_found';
  if (status === 503) return 'unavailable';
  return 'server';
}

export async function requestJson<T>(
  path: string,
  init: RequestInit & { timeoutMs?: number } = {},
): Promise<T> {
  const { timeoutMs = 15000, headers, ...rest } = init;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  const url = `${getApiBaseUrl()}${path.startsWith('/') ? path : `/${path}`}`;

  try {
    const response = await fetch(url, {
      ...rest,
      signal: controller.signal,
      credentials: 'include',
      headers: {
        Accept: 'application/json',
        ...(rest.body ? { 'Content-Type': 'application/json' } : {}),
        ...(getApiApiKey() ? { 'X-API-Key': getApiApiKey() as string } : {}),
        ...headers,
      },
    });

    if (!response.ok) {
      let code = `http_${response.status}`;
      let message = `Backend returned HTTP ${response.status}.`;
      try {
        const parsed = (await response.json()) as BackendErrorEnvelope;
        if (parsed.error?.code) code = parsed.error.code;
        if (parsed.error?.message) message = parsed.error.message;
      } catch {
        // non-JSON error body
      }
      throw new ApiClientError(message, {
        kind: classifyHttpStatus(response.status),
        code,
        status: response.status,
      });
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError(
        `Request timed out after ${Math.round(timeoutMs / 1000)}s.`,
        { kind: 'timeout', code: 'request_timeout' },
      );
    }
    throw new ApiClientError(
      'Unable to reach the FastAPI backend. Ensure uvicorn is running on the configured API URL.',
      { kind: 'network', code: 'api_unavailable' },
    );
  } finally {
    window.clearTimeout(timer);
  }
}

export function formatApiError(err: unknown): {
  title: string;
  message: string;
  code: string;
  kind: ApiErrorKind;
} {
  if (err instanceof ApiClientError) {
    const titles: Record<ApiErrorKind, string> = {
      network: 'Backend API Unavailable',
      timeout: 'Backend Request Timed Out',
      validation: 'Validation Error',
      not_found: 'Resource Not Found',
      unavailable: 'Model or Artifact Unavailable',
      server: 'Backend Server Error',
    };
    return {
      title: titles[err.kind],
      message: err.message,
      code: err.code,
      kind: err.kind,
    };
  }
  return {
    title: 'Unexpected Error',
    message: err instanceof Error ? err.message : 'An unknown error occurred.',
    code: 'unexpected_error',
    kind: 'server',
  };
}
