import { apiClient } from './client';

export const permissionsApi = {
  getPermissions: (role: string) => apiClient.get(`/permissions/${role}`).then(r => r.data),
  savePermissions: (role: string, data: unknown) => apiClient.post(`/permissions/${role}`, data).then(r => r.data),
  getMenuAssignments: (role: string) => apiClient.get(`/permissions/${role}/menu`).then(r => r.data),
  saveMenuAssignments: (role: string, data: unknown) => apiClient.post(`/permissions/${role}/menu`, data).then(r => r.data),
};
