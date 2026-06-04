import { apiClient } from './client';

export const masterApi = {
  // Lead Sources
  getLeadSources: (params?: Record<string, unknown>) => apiClient.get('/master/lead-sources', { params }).then(r => r.data),
  createLeadSource: (data: unknown) => apiClient.post('/master/lead-sources', data).then(r => r.data),
  updateLeadSource: (id: string, data: unknown) => apiClient.put(`/master/lead-sources/${id}`, data).then(r => r.data),
  deleteLeadSource: (id: string) => apiClient.delete(`/master/lead-sources/${id}`).then(r => r.data),

  // Lead For
  getLeadFor: (params?: Record<string, unknown>) => apiClient.get('/master/lead-for', { params }).then(r => r.data),
  createLeadFor: (data: unknown) => apiClient.post('/master/lead-for', data).then(r => r.data),
  updateLeadFor: (id: string, data: unknown) => apiClient.put(`/master/lead-for/${id}`, data).then(r => r.data),
  deleteLeadFor: (id: string) => apiClient.delete(`/master/lead-for/${id}`).then(r => r.data),
};
