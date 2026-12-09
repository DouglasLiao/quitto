/**
 * providerApi.ts — API calls for Provider domain
 */

import api from 'src/shared/api/client'
import type { Provider, PaginatedResponse } from 'src/shared/types'

export interface ProviderFilters {
  page?: number
  page_size?: number
  search?: string
}

export const getProviders = async (
  params?: ProviderFilters
): Promise<PaginatedResponse<Provider>> => {
  const searchParams = new URLSearchParams()

  if (params?.page) {
    searchParams.append('page', params.page.toString())
  }
  if (params?.page_size) {
    searchParams.append('page_size', params.page_size.toString())
  }
  if (params?.search) {
    searchParams.append('search', params.search)
  }

  const queryString = searchParams.toString()
  const url = `/providers/${queryString ? '?' + queryString : ''}`

  const { data } = await api.get<PaginatedResponse<Provider>>(url)
  return data
}

export const createProvider = async (
  provider: Omit<Provider, 'id'>
): Promise<Provider> => {
  const { data } = await api.post<Provider>('/providers/', provider)
  return data
}

export const updateProvider = async (
  id: number,
  provider: Partial<Provider>
): Promise<Provider> => {
  const { data } = await api.patch<Provider>(`/providers/${id}/`, provider)
  return data
}

export const deleteProvider = async (id: number): Promise<void> => {
  await api.delete(`/providers/${id}/`)
}

export interface BulkVTFareResult {
  updated: number
  vt_fare: string
}

/**
 * Update the VT fare for every VT-enabled provider of the tenant in a single
 * server-side transaction (replaces the old N-request Promise.all client loop).
 */
export const bulkUpdateVTFare = async (
  vtFare: string
): Promise<BulkVTFareResult> => {
  const { data } = await api.post<BulkVTFareResult>(
    '/providers/bulk-vt-fare/',
    {
      vt_fare: vtFare,
    }
  )
  return data
}
