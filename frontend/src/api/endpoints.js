import { apiDownloadBlob, apiRequest } from './client';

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
  getDashboard: () => apiRequest('/users/me/dashboard'),
};

export const fraudApi = {
  analyze: (payload) => apiRequest('/fraud/analyze', { method: 'POST', body: payload }),
  getHistory: (limit = 20) => apiRequest(`/fraud/history?limit=${limit}`),
  getAnalysis: (id) => apiRequest(`/fraud/analyses/${id}`),
};

export const networkApi = {
  getGraph: (focusEntityId = null, maxNodes = 50) => {
    const params = new URLSearchParams({ max_nodes: String(maxNodes) });
    if (focusEntityId) params.set('focus_entity_id', focusEntityId);
    return apiRequest(`/network/graph?${params.toString()}`);
  },
  getEntityDetail: (entityId) => apiRequest(`/network/entity/${entityId}`),
};

export const intelligenceApi = {
  submitReport: (payload) =>
    apiRequest('/intelligence/reports', { method: 'POST', body: payload }),
  listEntities: (limit = 25) => apiRequest(`/intelligence/entities?limit=${limit}`),
};

export const loansApi = {
  analyze: (payload) => apiRequest('/loans/analyze', { method: 'POST', body: payload }),
  analyzeWithDocument: (formData) =>
    apiRequest('/loans/analyze-document', { method: 'POST', body: formData }),
  getHistory: (limit = 20) => apiRequest(`/loans/history?limit=${limit}`),
  getAnalysis: (id) => apiRequest(`/loans/analyses/${id}`),
};

export const analysesApi = {
  list: ({ module = 'all', riskLevel = 'all', limit = 50 } = {}) => {
    const params = new URLSearchParams({
      module,
      risk_level: riskLevel,
      limit: String(limit),
    });
    return apiRequest(`/analyses?${params.toString()}`);
  },
  getDetail: (id) => apiRequest(`/analyses/${id}`),
};

export const reportsApi = {
  list: ({ module = 'all', riskLevel = 'all', limit = 50 } = {}) => {
    const params = new URLSearchParams({
      module,
      risk_level: riskLevel,
      limit: String(limit),
    });
    return apiRequest(`/reports?${params.toString()}`);
  },
  getDetail: (analysisId) => apiRequest(`/reports/${analysisId}`),
  downloadPdf: (analysisId) =>
    apiDownloadBlob(
      `/reports/${analysisId}/export?format=pdf`,
      `trustloop-report-${analysisId}.pdf`
    ),
};

export const notificationsApi = {
  list: ({ unreadOnly = false, severity = 'all', limit = 30, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      unread_only: String(unreadOnly),
      severity,
      limit: String(limit),
      offset: String(offset),
    });
    return apiRequest(`/notifications?${params.toString()}`);
  },
  markRead: (id) => apiRequest(`/notifications/${id}/read`, { method: 'PATCH' }),
  markAllRead: () => apiRequest('/notifications/read-all', { method: 'POST' }),
};

export const adminApi = {
  getOverview: () => apiRequest('/admin/overview'),
  listReports: ({ moderationStatus = 'all', limit = 30, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      moderation_status: moderationStatus,
      limit: String(limit),
      offset: String(offset),
    });
    return apiRequest(`/admin/reports?${params.toString()}`);
  },
  moderateReport: (id, payload) =>
    apiRequest(`/admin/reports/${id}/moderate`, { method: 'PATCH', body: payload }),
  listEntities: ({ verificationStatus = 'all', flaggedOnly = false, limit = 30, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      verification_status: verificationStatus,
      flagged_only: String(flaggedOnly),
      limit: String(limit),
      offset: String(offset),
    });
    return apiRequest(`/admin/entities?${params.toString()}`);
  },
  updateEntityStatus: (entityId, payload) =>
    apiRequest(`/admin/entities/${entityId}`, { method: 'PATCH', body: payload }),
  listLenders: ({ includeArchived = false, limit = 50, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      include_archived: String(includeArchived),
      limit: String(limit),
      offset: String(offset),
    });
    return apiRequest(`/admin/lenders?${params.toString()}`);
  },
  createLender: (payload) => apiRequest('/admin/lenders', { method: 'POST', body: payload }),
  updateLender: (id, payload) =>
    apiRequest(`/admin/lenders/${id}`, { method: 'PATCH', body: payload }),
  deleteLender: (id) => apiRequest(`/admin/lenders/${id}`, { method: 'DELETE' }),
  listAnalyses: ({ module = 'all', riskLevel = 'all', limit = 30, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      module,
      risk_level: riskLevel,
      limit: String(limit),
      offset: String(offset),
    });
    return apiRequest(`/admin/analyses?${params.toString()}`);
  },
  listAuditLogs: ({ action = '', resourceType = '', limit = 50, offset = 0 } = {}) => {
    const params = new URLSearchParams({
      limit: String(limit),
      offset: String(offset),
    });
    if (action) params.set('action', action);
    if (resourceType) params.set('resource_type', resourceType);
    return apiRequest(`/admin/audit-logs?${params.toString()}`);
  },
};
