import { apiClient } from './client';

export const tasksApi = {
  getTasks: (params?: Record<string, unknown>) => apiClient.get('/tasks', { params }).then(r => r.data),
  createTask: (data: unknown) => apiClient.post('/tasks', data).then(r => r.data),
  updateTask: (id: string, data: unknown) => apiClient.put(`/tasks/${id}`, data).then(r => r.data),
  deleteTask: (id: string) => apiClient.delete(`/tasks/${id}`).then(r => r.data),

  getCategories: () => apiClient.get('/tasks/categories').then(r => r.data),
  createCategory: (data: unknown) => apiClient.post('/tasks/categories', data).then(r => r.data),
  updateCategory: (id: string, data: unknown) => apiClient.put(`/tasks/categories/${id}`, data).then(r => r.data),
  deleteCategory: (id: string) => apiClient.delete(`/tasks/categories/${id}`).then(r => r.data),

  getLabels: () => apiClient.get('/tasks/labels').then(r => r.data),
  createLabel: (data: unknown) => apiClient.post('/tasks/labels', data).then(r => r.data),
  updateLabel: (id: string, data: unknown) => apiClient.put(`/tasks/labels/${id}`, data).then(r => r.data),
  deleteLabel: (id: string) => apiClient.delete(`/tasks/labels/${id}`).then(r => r.data),
};
