import apiClient from './client'
import type { User, CreateUserPayload } from '../types'

export const usersApi = {
  /** Get all users */
  getUsers: async (): Promise<User[]> => {
    const { data } = await apiClient.get<User[]>('/users')
    return data
  },

  /** Get single user */
  getUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.get<User>(`/users/${id}`)
    return data
  },

  /** Create a new user */
  createUser: async (payload: CreateUserPayload): Promise<User> => {
    const { data } = await apiClient.post<User>('/users', payload)
    return data
  },

  /** Update user */
  updateUser: async (
    id: string,
    payload: Partial<Omit<CreateUserPayload, 'password'>> & { is_active?: boolean }
  ): Promise<User> => {
    const { data } = await apiClient.patch<User>(`/users/${id}`, payload)
    return data
  },

  /** Deactivate a user */
  deactivateUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.post<User>(`/users/${id}/deactivate`)
    return data
  },

  /** Reactivate a user */
  reactivateUser: async (id: string): Promise<User> => {
    const { data } = await apiClient.post<User>(`/users/${id}/reactivate`)
    return data
  },

  /** Delete user */
  deleteUser: async (id: string): Promise<void> => {
    await apiClient.delete(`/users/${id}`)
  },

  /** Get agents only */
  getAgents: async (): Promise<User[]> => {
    const { data } = await apiClient.get<User[]>('/users', {
      params: { role: 'agent,senior_agent' },
    })
    return data
  },
}
