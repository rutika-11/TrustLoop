const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1'
).replace(/\/$/, '');

const STORAGE_KEY = 'trustloop_auth_tokens';

export function getStoredTokens() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setStoredTokens(tokens) {
  if (!tokens) {
    localStorage.removeItem(STORAGE_KEY);
    return;
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
}

export class ApiError extends Error {
  constructor(message, status, code = 'api_error', details = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function parseError(response) {
  try {
    const payload = await response.json();
    const err = payload?.error;
    if (err?.message) {
      return new ApiError(err.message, response.status, err.code, err.details || null);
    }
    if (payload?.detail) {
      return new ApiError(String(payload.detail), response.status);
    }
  } catch {
    // Non-JSON error response
  }
  return new ApiError(`Request failed with status ${response.status}.`, response.status);
}

let refreshPromise = null;

async function attemptTokenRefresh() {
  const tokens = getStoredTokens();
  if (!tokens?.refresh_token) return null;

  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: tokens.refresh_token }),
    })
      .then(async (res) => {
        if (!res.ok) {
          setStoredTokens(null);
          return null;
        }
        const nextTokens = await res.json();
        setStoredTokens(nextTokens);
        return nextTokens;
      })
      .catch(() => {
        setStoredTokens(null);
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

export async function apiRequest(path, options = {}, retryOn401 = true) {
  const { method = 'GET', body, auth = true, headers = {} } = options;
  const tokens = getStoredTokens();

  const requestHeaders = { ...headers };
  if (body !== undefined && !(body instanceof FormData)) {
    requestHeaders['Content-Type'] = 'application/json';
  }
  if (auth && tokens?.access_token) {
    requestHeaders.Authorization = `Bearer ${tokens.access_token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: requestHeaders,
      body:
        body === undefined
          ? undefined
          : body instanceof FormData
            ? body
            : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      'Unable to reach the TrustLoop API server. Confirm the backend is running on port 8000.',
      0,
      'network_error'
    );
  }

  if (response.status === 401 && auth && retryOn401 && tokens?.refresh_token) {
    const nextTokens = await attemptTokenRefresh();
    if (nextTokens?.access_token) {
      return apiRequest(path, options, false);
    }
  }

  if (!response.ok) {
    throw await parseError(response);
  }

  if (response.status === 204) {
    return null;
  }
  return response.json();
}

export async function apiDownloadBlob(path, filename, retryOn401 = true) {
  const tokens = getStoredTokens();
  const headers = {};
  if (tokens?.access_token) {
    headers.Authorization = `Bearer ${tokens.access_token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'GET',
    headers,
  });

  if (response.status === 401 && retryOn401 && tokens?.refresh_token) {
    const nextTokens = await attemptTokenRefresh();
    if (nextTokens?.access_token) {
      return apiDownloadBlob(path, filename, false);
    }
  }

  if (!response.ok) {
    throw await parseError(response);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export { API_BASE_URL };
