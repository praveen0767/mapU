const API_BASE = process.env.NEXT_PUBLIC_API_URL || '/api/v1';

export class ApiError extends Error {
  status: number;
  code: string;
  requestId?: string;
  details?: unknown;

  constructor(
    status: number,
    code: string,
    message: string,
    requestId?: string,
    details?: unknown
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<T> {
  const { timeoutMs = 45000, ...fetchOptions } = options;
  const method = (fetchOptions.method || 'GET').toUpperCase();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(fetchOptions.headers as Record<string, string> | undefined),
  };

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = getCookie('mapu_csrf');
    if (csrf) {
      headers['X-CSRF-Token'] = csrf;
    }
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...fetchOptions,
      credentials: 'include',
      headers,
      signal: fetchOptions.signal ?? controller.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(408, 'REQUEST_TIMEOUT', 'Request timed out. Please retry.');
    }
    throw new ApiError(0, 'NETWORK_ERROR', 'Network error while contacting mapU API.');
  } finally {
    clearTimeout(timer);
  }

  if (!res.ok) {
    let errBody: { code?: string; message?: string; requestId?: string; details?: unknown } = {};
    try {
      errBody = await res.json();
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(
      res.status,
      errBody.code || 'REQUEST_FAILED',
      errBody.message || `Request failed with status ${res.status}`,
      errBody.requestId,
      errBody.details
    );
  }

  if (res.status === 204 || res.headers.get('content-length') === '0') {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

export async function apiDownloadFile(
  path: string,
  options: RequestInit = {},
  fallbackFilename = 'mapu-report.xlsx'
): Promise<string> {
  const method = (options.method || 'POST').toUpperCase();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = getCookie('mapu_csrf');
    if (csrf) {
      headers['X-CSRF-Token'] = csrf;
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    credentials: 'include',
    headers,
  });

  if (!res.ok) {
    let errBody: { code?: string; message?: string; requestId?: string; details?: unknown } = {};
    try {
      errBody = await res.json();
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(
      res.status,
      errBody.code || 'EXPORT_FAILED',
      errBody.message || `Export failed with status ${res.status}`,
      errBody.requestId,
      errBody.details
    );
  }

  const disposition = res.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="([^"]+)"/i);
  const filename = match ? match[1] : fallbackFilename;

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  return filename;
}
