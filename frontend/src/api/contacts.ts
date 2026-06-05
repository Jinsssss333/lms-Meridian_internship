import { apiClient } from './client';

export const contactsApi = {
  getContacts: (params?: Record<string, unknown>) => apiClient.get('/contacts', { params }).then(r => r.data),
  getContact: (id: string) => apiClient.get(`/contacts/${id}`).then(r => r.data),
  createContact: (data: unknown) => apiClient.post('/contacts', data).then(r => r.data),
  updateContact: (id: string, data: unknown) => apiClient.put(`/contacts/${id}`, data).then(r => r.data),
  deleteContact: (id: string) => apiClient.delete(`/contacts/${id}`).then(r => r.data),
  bulkDelete: (ids: string[]) => apiClient.post('/contacts/bulk-delete', { ids }).then(r => r.data),
  importContacts: (formData: FormData) => apiClient.post('/contacts/import', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then(r => r.data),

  getFollowups: (contactId: string) => apiClient.get(`/contacts/${contactId}/followups`).then(r => r.data),
  addFollowup: (contactId: string, data: unknown) => apiClient.post(`/contacts/${contactId}/followups`, data).then(r => r.data),

  getFreshFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/fresh', { params }).then(r => r.data),
  getRepeatFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/repeat', { params }).then(r => r.data),
  getTodayFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/today', { params }).then(r => r.data),
  getBulkFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/bulk-followup', { params }).then(r => r.data),
};

