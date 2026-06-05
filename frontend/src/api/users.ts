import { apiClient } from './client'
import type { User } from '../types'

export type CreateUserPayload = {
  first_name: string;
  last_name: string;
  email: string;
  role: string;
  team_id?: string;
  is_eligible_for_routing?: boolean;
  max_active_leads_cap?: number;
}

export const usersApi = {
  getUsers: async (): Promise<User[]> => {
    const { data } = await apiClient.get<{items: User[]}>('/users')
    return data.items
  },

  getUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.get<User>(`/users/${id}`)
    return data
  },

  createUser: async (payload: CreateUserPayload): Promise<User> => {
    const { data } = await apiClient.post<User>('/users', payload)
    return data
  },

  updateUser: async (
    id: string,
    payload: Partial<Omit<CreateUserPayload, 'email'>> & { is_active?: boolean }
  ): Promise<User> => {
    const { data } = await apiClient.patch<User>(`/users/${id}`, payload)
    return data
  },

  deactivateUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.post<User>(`/users/${id}/deactivate`)
    return data
  },

  reactivateUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.post<User>(`/users/${id}/reactivate`)
    return data
  },

  deleteUser: async (id: string): Promise<void> => {
    await apiClient.delete(`/users/${id}`)
  },

  getAgents: async (): Promise<User[]> => {
    const { data } = await apiClient.get<{items: User[]}>('/users', {
      params: { role: 'Sales Executive,TL' },
    })
    return data.items || []
  },
}
