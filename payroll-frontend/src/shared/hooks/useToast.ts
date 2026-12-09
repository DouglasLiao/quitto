import { useMemo } from 'react'
import { useSnackbar, type OptionsObject } from 'notistack'

/**
 * Typed shortcuts for notistack.
 *
 * The return value is intentionally memoized. Previously this hook returned a
 * new object literal on every render, breaking memoization for callers that put
 * it in dependency arrays — notably `resetInactivityTimer` in AuthContext (F-10).
 *
 * `enqueueSnackbar` is stable in notistack v3, so this useMemo never invalidates
 * in practice.
 */
export const useToast = () => {
  const { enqueueSnackbar } = useSnackbar()

  return useMemo(
    () => ({
      success: (message: string, options?: OptionsObject) => {
        enqueueSnackbar(message, { variant: 'success', ...options })
      },
      error: (message: string, options?: OptionsObject) => {
        enqueueSnackbar(message, { variant: 'error', ...options })
      },
      warning: (message: string, options?: OptionsObject) => {
        enqueueSnackbar(message, { variant: 'warning', ...options })
      },
      info: (message: string, options?: OptionsObject) => {
        enqueueSnackbar(message, { variant: 'info', ...options })
      },
    }),
    [enqueueSnackbar]
  )
}
