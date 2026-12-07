/**
 * apiError.ts — single parser for the backend's unified error envelope.
 *
 * Backend shape (core.exceptions.custom_exception_handler):
 *   { "error": { "code": string, "message": string,
 *                "field_errors": { [field: string]: string[] } } }
 */
import { AxiosError } from 'axios'

interface ApiErrorEnvelope {
  error?: {
    code?: string
    message?: string
    field_errors?: Record<string, string[]>
  }
}

const GENERIC_MESSAGE = 'Ocorreu um erro. Tente novamente.'

/** Per-field validation errors ({} when none), for form field highlighting. */
export function getFieldErrors(err: unknown): Record<string, string[]> {
  const data = (err as AxiosError<ApiErrorEnvelope>)?.response?.data
  return data?.error?.field_errors ?? {}
}

/** A single human-readable message for alerts/toasts. */
export function extractApiError(err: unknown): string {
  const axiosErr = err as AxiosError<ApiErrorEnvelope>
  const envelope = axiosErr?.response?.data?.error

  if (envelope?.message) return envelope.message

  const fieldErrors = envelope?.field_errors
  if (fieldErrors) {
    const first = Object.values(fieldErrors)[0]
    if (first && first.length > 0) return first[0]
  }

  if (axiosErr?.message) return axiosErr.message
  return GENERIC_MESSAGE
}
