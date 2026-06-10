import { apiClient } from './client';

export const templatesApi = {
  getEmailTemplates: () => apiClient.get('/templates/email').then(r => r.data),
  createEmailTemplate: (data: unknown) => apiClient.post('/templates/email', data).then(r => r.data),
  updateEmailTemplate: (id: string, data: unknown) => apiClient.put(`/templates/email/${id}`, data).then(r => r.data),
  deleteEmailTemplate: (id: string) => apiClient.delete(`/templates/email/${id}`).then(r => r.data),

  getWhatsAppTemplates: () => apiClient.get('/templates/whatsapp').then(r => r.data),
  createWhatsAppTemplate: (data: unknown) => apiClient.post('/templates/whatsapp', data).then(r => r.data),
  updateWhatsAppTemplate: (id: string, data: unknown) => apiClient.put(`/templates/whatsapp/${id}`, data).then(r => r.data),
  deleteWhatsAppTemplate: (id: string) => apiClient.delete(`/templates/whatsapp/${id}`).then(r => r.data),
};
