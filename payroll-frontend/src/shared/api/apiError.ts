/**
 * apiError.ts — single parser for the backend's unified error envelope.
 *
 * Backend shape (core.exceptions.custom_exception_handler):
 *   { "error": { "code": string, "message": string,
 *                "field_errors": { [field: string]: string[] } } }
 */
import { AxiosError } from 'axios'

import { translateMessage } from 'src/i18n'

export interface ApiErrorEnvelope {
  error?: {
    code?: string
    message?: string
    field_errors?: Record<string, string[]>
  }
}

const GENERIC_MESSAGE = 'An error occurred. Please try again.'

/** Per-field validation errors ({} when none), for form field highlighting. */
export function getFieldErrors(err: unknown): Record<string, string[]> {
  const data = (err as AxiosError<ApiErrorEnvelope>)?.response?.data
  return data?.error?.field_errors ?? {}
}

/**
 * A single human-readable message for alerts/toasts.
 *
 * Precedence order:
 *   1. `error.message` from the backend envelope (most specific);
 *   2. first entry in `field_errors`;
 *   3. caller `fallback` (action context);
 *   4. axios transport error message;
 *   5. generic translated fallback message.
 */
export function extractApiError(err: unknown, fallback?: string): string {
  const axiosErr = err as AxiosError<ApiErrorEnvelope>
  const envelope = axiosErr?.response?.data?.error

  if (envelope?.message) return translateMessage(envelope.message)

  const fieldErrors = envelope?.field_errors
  if (fieldErrors) {
    const first = Object.values(fieldErrors)[0]
    if (first && first.length > 0) return translateMessage(first[0])
  }

  if (fallback) return translateMessage(fallback)
  if (axiosErr?.message) return axiosErr.message
  return translateMessage('error.generic') || GENERIC_MESSAGE
}
