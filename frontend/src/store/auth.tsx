import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import type { User, TokenResponse } from '../types';
import { apiClient } from '../api/client';

interface AuthState {
  user: User | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
}

interface AuthContextType extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

const TOKEN_KEY = 'lms_access_token';
const REFRESH_KEY = 'lms_refresh_token';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    accessToken: localStorage.getItem(TOKEN_KEY),
    isAuthenticated: false,
    isLoading: true,
  });

  const fetchCurrentUser = useCallback(async () => {
    try {
      const { data } = await apiClient.get<User>('/auth/me');
      setState(s => ({ ...s, user: data, isAuthenticated: true }));
    } catch {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(REFRESH_KEY);
      delete apiClient.defaults.headers.common['Authorization'];
      setState(s => ({ ...s, user: null, accessToken: null, isAuthenticated: false }));
    }
  }, []);

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (token) {
      apiClient.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      fetchCurrentUser().finally(() => {
        setState(s => ({ ...s, isLoading: false }));
      });
    } else {
      setState(s => ({ ...s, isLoading: false }));
    }
  }, [fetchCurrentUser]);

  const login = useCallback(async (email: string, password: string) => {
    const formData = new FormData();
    formData.append('username', email);
    formData.append('password', password);

    const { data } = await apiClient.post<TokenResponse>('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });

    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(REFRESH_KEY, data.refresh_token);
    apiClient.defaults.headers.common['Authorization'] = `Bearer ${data.access_token}`;

    setState(s => ({ ...s, accessToken: data.access_token }));
    await fetchCurrentUser();
  }, [fetchCurrentUser]);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
    delete apiClient.defaults.headers.common['Authorization'];
    setState({ user: null, accessToken: null, isAuthenticated: false, isLoading: false });
  }, []);

  return (
    <AuthContext.Provider value={{ ...state, login, logout, refreshUser: fetchCurrentUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
