/**
 * Tests for apiError — the backend error envelope parser.
 *
 * Contract (core.exceptions.custom_exception_handler):
 *   { "error": { "code", "message", "field_errors": { field: string[] } } }
 *
 * Matters because it decides whether the user sees the real backend message
 * or transport noise ("Request failed with status code 400").
 */

import { describe, it, expect } from 'vitest'
import { AxiosError } from 'axios'
import { extractApiError, getFieldErrors } from 'src/shared/api/apiError'

const GENERIC = 'Ocorreu um erro. Tente novamente.'

/** Builds an AxiosError with the backend envelope in the response. */
const makeAxiosError = (data: unknown, status = 400): AxiosError => {
  const err = new AxiosError('Request failed with status code ' + status)
  err.response = {
    data,
    status,
    statusText: 'Bad Request',
    headers: {},
    config: {} as never,
  }
  return err
}

describe('extractApiError', () => {
  it('prefers the backend envelope message', () => {
    const err = makeAxiosError({
      error: {
        code: 'invalid_state',
        message: 'Closed payroll cannot be reopened',
      },
    })

    expect(extractApiError(err)).toBe('Closed payroll cannot be reopened')
  })

  it('does NOT leak axios transport message when an envelope is present', () => {
    const err = makeAxiosError({
      error: { message: 'Inactive provider' },
    })

    expect(extractApiError(err)).not.toContain('status code')
  })

  it('falls back to the first field_error when there is no message', () => {
    const err = makeAxiosError({
      error: {
        field_errors: {
          document: ['Invalid CPF', 'CPF already registered'],
        },
      },
    })

    expect(extractApiError(err)).toBe('Invalid CPF')
  })

  it('ignores empty field_errors and continues to fallback', () => {
    const err = makeAxiosError({ error: { field_errors: { document: [] } } })

    // Without message and without usable field error, axios message remains.
    expect(extractApiError(err)).toContain('status code')
  })

  it('uses axios message when response has no envelope', () => {
    const err = makeAxiosError({ detail: 'something different' })

    expect(extractApiError(err)).toBe('Request failed with status code 400')
  })

  it('returns generic message for error without response or message', () => {
    expect(extractApiError({})).toBe(GENERIC)
    expect(extractApiError(null)).toBe(GENERIC)
    expect(extractApiError(undefined)).toBe(GENERIC)
  })

  describe('caller fallback', () => {
    it('backend message wins over fallback', () => {
      const err = makeAxiosError({
        error: { message: 'Company already approved' },
      })

      expect(extractApiError(err, 'Error approving company.')).toBe(
        'Company already approved'
      )
    })

    it('field_error wins over fallback', () => {
      const err = makeAxiosError({
        error: { field_errors: { plan: ['Plan does not exist'] } },
      })

      expect(extractApiError(err, 'Error updating subscription.')).toBe(
        'Plan does not exist'
      )
    })

    it('uses fallback when backend says nothing useful', () => {
      const err = makeAxiosError({ detail: 'no envelope' }, 500)

      expect(extractApiError(err, 'Error approving company.')).toBe(
        'Error approving company.'
      )
    })

    it('fallback takes precedence over axios transport message', () => {
      const err = makeAxiosError({}, 400)

      // Without fallback it would leak "Request failed with status code 400".
      expect(extractApiError(err)).toContain('status code')
      expect(extractApiError(err, 'Error removing template.')).toBe(
        'Error removing template.'
      )
    })

    it('uses fallback for error without any response', () => {
      expect(extractApiError(new Error('network'), 'Error downloading.')).toBe(
        'Error downloading.'
      )
    })
  })

  it('does not throw on unexpected shapes', () => {
    expect(() => extractApiError('loose string')).not.toThrow()
    expect(() => extractApiError(42)).not.toThrow()
    expect(() => extractApiError(makeAxiosError(null))).not.toThrow()
  })
})

describe('getFieldErrors', () => {
  it('extracts field error map', () => {
    const err = makeAxiosError({
      error: {
        field_errors: {
          document: ['Invalid CPF'],
          email: ['Email already in use'],
        },
      },
    })

    expect(getFieldErrors(err)).toEqual({
      document: ['Invalid CPF'],
      email: ['Email already in use'],
    })
  })

  it('returns empty object when there are no field errors', () => {
    expect(getFieldErrors(makeAxiosError({ error: { message: 'x' } }))).toEqual(
      {}
    )
    expect(getFieldErrors({})).toEqual({})
    expect(getFieldErrors(null)).toEqual({})
  })

  it('returns empty object — never undefined — for unknown error', () => {
    // Forms spread the return value; undefined would crash the screen.
    const result = getFieldErrors('anything')
    expect(result).toEqual({})
    expect(result).not.toBeUndefined()
  })
})
