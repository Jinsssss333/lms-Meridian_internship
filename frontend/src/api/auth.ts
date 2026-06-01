import apiClient from './client'
import type { AuthTokens, LoginPayload, User } from '../types'

export const authApi = {
  /** Login with email + password */
  login: async (payload: LoginPayload): Promise<AuthTokens> => {
    // FastAPI OAuth2 form format
    const form = new URLSearchParams()
    form.append('username', payload.email)
    form.append('password', payload.password)

    const { data } = await apiClient.post<AuthTokens>('/auth/login', form, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    return data
  },

  /** Refresh access token */
  refresh: async (refreshToken: string): Promise<AuthTokens> => {
    const { data } = await apiClient.post<AuthTokens>('/auth/refresh', {
      refresh_token: refreshToken,
    })
    return data
  },

  /** Logout (invalidate refresh token on server) */
  logout: async (): Promise<void> => {
    const refreshToken = localStorage.getItem('refresh_token')
    try {
      await apiClient.post('/auth/logout', { refresh_token: refreshToken })
    } catch {
      // Silently fail if server returns error on logout
    } finally {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
    }
  },

  /** Get currently authenticated user */
  getCurrentUser: async (): Promise<User> => {
    const { data } = await apiClient.get<User>('/auth/me')
    return data
  },

  /** Change password */
  changePassword: async (currentPassword: string, newPassword: string): Promise<void> => {
    await apiClient.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    })
  },
}
