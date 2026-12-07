/**
 * client.ts — Shared Axios instance
 *
 * Exports the shared axios instance used by all feature API files.
 * Feature code imports domain functions directly from their feature api modules:
 *   import { getPayrolls } from 'src/features/payroll/api/payrollApi'
 *   import { getProviders } from 'src/features/providers/api/providerApi'
 *   import { getDashboardStats } from 'src/features/dashboard/api/dashboardApi'
 */

import axios, { AxiosError } from 'axios'

// Single API base URL for the whole app (standardized on VITE_API_BASE_URL).
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/'

if (import.meta.env.PROD && !import.meta.env.VITE_API_BASE_URL) {
  throw new Error(
    'VITE_API_BASE_URL must be defined in production builds (missing env var).'
  )
}

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true, // Enable sending cookies (JWT tokens) with requests
})

// Last-resort 401 handler for ALL calls (domain + auth). Normal session
// navigation is handled by AuthContext via the router; this is the fallback
// when no Router hook is available (inside an interceptor). Guarded against
// redirect loops on the /login page and single-flighted via sessionStorage.
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (
      error.response?.status === 401 &&
      !window.location.pathname.includes('/login')
    ) {
      if (!sessionStorage.getItem('auth_redirect')) {
        sessionStorage.setItem('auth_redirect', 'true')
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

export default api

// ── Legacy: Payments (kept here since not yet extracted) ──────────────────────

import type { Payment, PaginatedResponse } from 'src/shared/types'

export const getPayments = async () => {
  const { data } = await api.get<PaginatedResponse<Payment>>('/payments/')
  return data.results
}

export const createPayment = async (
  payment: Omit<Payment, 'id' | 'total_calculated'>
) => {
  const { data } = await api.post<Payment>('/payments/', payment)
  return data
}

export const payPayment = async (id: number) => {
  const { data } = await api.post<Payment>(`/payments/${id}/pay/`)
  return data
}
