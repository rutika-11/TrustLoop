import { apiRequest } from './client';

export const healthApi = {
  getServiceHealth: () => apiRequest('/health', { auth: false }),
  getDatabaseHealth: async () => {
    try {
      return await apiRequest('/health/db', { auth: false });
    } catch (err) {
      // /health/db intentionally returns 503 when unconfigured or unreachable
      if (err.status === 503) {
        return {
          status: 'unavailable',
          dialect: 'postgresql',
          message: err.message || 'Database is not yet connected.',
        };
      }
      throw err;
    }
  },
};

export const authApi = {
  register: (payload) =>
    apiRequest('/auth/register', { method: 'POST', body: payload, auth: false }),
  login: (payload) =>
    apiRequest('/auth/login', { method: 'POST', body: payload, auth: false }),
  logout: (refreshToken) =>
    apiRequest('/auth/logout', {
      method: 'POST',
      body: { refresh_token: refreshToken || null },
      auth: false,
    }),
  getMe: () => apiRequest('/users/me'),
  updateMe: (payload) => apiRequest('/users/me', { method: 'PATCH', body: payload }),
};
