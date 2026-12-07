import api from 'src/shared/api/client'

/**
 * authApi.ts — Authentication & Registration API
 *
 * All routes are under /users/auth/ (moved from /auth/ in the users/ app refactor).
 * Uses the single shared axios instance (src/shared/api/client) so the 401
 * interceptor and cookie/base-URL config apply uniformly to every call.
 */

// ── Types ─────────────────────────────────────────────────────────────────────

export interface User {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  role: 'SUPER_ADMIN' | 'CUSTOMER_ADMIN' | 'PROVIDER'
  role_display: string
  company: number | null
  company_name: string | null
  company_cnpj?: string | null
  inactivity_timeout: number
  created_at: string
}

export interface LoginResponse {
  access: string
  refresh: string
  user: User
}

// ── Auth API ──────────────────────────────────────────────────────────────────

export const authApi = {
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const { data } = await api.post<LoginResponse>('/users/auth/token/', {
      username,
      password,
    })
    // Clear the one-shot 401-redirect guard on a successful login.
    sessionStorage.removeItem('auth_redirect')
    return data
  },

  getCurrentUser: async (): Promise<User> => {
    const { data } = await api.get<User>('/users/auth/me/')
    return data
  },

  logout: async (): Promise<void> => {
    await api.post('/users/auth/logout/')
  },

  updateTimeout: async (
    timeout: number
  ): Promise<{ message: string; timeout: number }> => {
    const { data } = await api.post('/users/auth/update-timeout/', {
      timeout,
    })
    return data
  },

  changePassword: async (
    oldPassword: string,
    newPassword: string
  ): Promise<{ message: string }> => {
    const { data } = await api.post('/users/auth/change-password/', {
      old_password: oldPassword,
      new_password: newPassword,
    })
    return data
  },

  requestPasswordReset: async (email: string): Promise<{ message: string }> => {
    const { data } = await api.post(
      '/users/auth/password-reset/request/',
      { email }
    )
    return data
  },

  confirmPasswordReset: async (
    token: string,
    newPassword: string,
    confirmPassword: string
  ): Promise<{ message: string }> => {
    const { data } = await api.post(
      '/users/auth/password-reset/confirm/',
      {
        token,
        new_password: newPassword,
        new_password_confirm: confirmPassword,
      }
    )
    return data
  },

  register: async (data: {
    email: string
    username: string
    password: string
    password_confirm: string
    first_name?: string
    last_name?: string
    company_name: string
    company_cnpj: string
    company_phone?: string
  }): Promise<{ message: string; user: User }> => {
    const { data: response } = await api.post(
      '/users/auth/register/',
      data
    )
    return response
  },
}

export default api
