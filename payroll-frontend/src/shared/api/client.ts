/**
 * client.ts — Shared Axios instance
 *
 * Exports the shared axios instance used by all feature API files.
 * Feature code imports domain functions directly from their feature api modules:
 *   import { getPayrolls } from 'src/features/payroll/api/payrollApi'
 *   import { getProviders } from 'src/features/providers/api/providerApi'
 *   import { getDashboardStats } from 'src/features/dashboard/api/dashboardApi'
 */

import axios from 'axios'

// Get API base URL from environment variables
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/'

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true, // Enable sending cookies (JWT tokens) with requests
})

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
