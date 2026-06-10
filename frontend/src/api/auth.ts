import { apiClient } from './client'
import type { User, TokenResponse, OTPPendingResponse } from '../types'

export type LoginPayload = { email: string; password: string }
export type OTPVerifyPayload = { email: string; otp: string }
export type InvitePayload = { email: string; first_name: string; last_name: string; role?: string; team_id?: string }
export type ActivatePayload = { invitation_token: string; password: string; confirm_password: string }

export const authApi = {
  /**
   * Step 1 — Validate credentials.
   * Returns masked email + "OTP sent" message (not a token).
   */
  login: async (payload: LoginPayload): Promise<OTPPendingResponse> => {
    const { data } = await apiClient.post<OTPPendingResponse>('/auth/login', payload)
    return data
  },

  /**
   * Step 2 — Validate 6-digit OTP.
   * Returns JWT access_token + refresh_token stamped with role + team_id.
   */
  verifyOtp: async (payload: OTPVerifyPayload): Promise<TokenResponse> => {
    const { data } = await apiClient.post<TokenResponse>('/auth/verify-otp', payload)
    return data
  },

  /** Refresh access token using refresh token */
  refresh: async (refreshToken: string): Promise<TokenResponse> => {
    const { data } = await apiClient.post<TokenResponse>('/auth/refresh', {
      refresh_token: refreshToken,
    })
    return data
  },

  /** Logout — clears server-side refresh token */
  logout: async (): Promise<void> => {
    try {
      await apiClient.post('/auth/logout')
    } catch {
      // Silently fail — always clear local storage regardless
    } finally {
      localStorage.removeItem('lms_access_token')
      localStorage.removeItem('lms_refresh_token')
    }
  },

  /** Get current authenticated user profile */
  getCurrentUser: async (): Promise<User> => {
    const { data } = await apiClient.get<User>('/auth/me')
    return data
  },

  /** Sales Head provisions a new employee via invite */
  inviteEmployee: async (payload: InvitePayload): Promise<{ detail: string; user_id: string }> => {
    const { data } = await apiClient.post('/auth/invite', payload)
    return data
  },

  /** Employee activates their account via invite token */
  activateAccount: async (payload: ActivatePayload): Promise<{ detail: string }> => {
    const { data } = await apiClient.post('/auth/activate', payload)
    return data
  },

  /** Request a password reset email */
  forgotPassword: async (email: string): Promise<{ detail: string }> => {
    const { data } = await apiClient.post('/auth/forgot-password', { email })
    return data
  },

  /** Reset password using the reset token */
  resetPassword: async (token: string, new_password: string): Promise<{ detail: string }> => {
    const { data } = await apiClient.post('/auth/reset-password', { token, new_password })
    return data
  },
}
