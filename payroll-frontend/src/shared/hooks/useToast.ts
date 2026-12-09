import { useMemo } from 'react'
import { useSnackbar, type OptionsObject } from 'notistack'

/**
 * Atalhos tipados para o notistack.
 *
 * O retorno é memoizado de propósito. Antes disto o hook devolvia um objeto
 * literal novo a cada render, o que quebrava a memoização de quem o colocava
 * em array de dependências — em particular o `useCallback` de
 * `resetInactivityTimer` no AuthContext, cujo `useEffect` passava a re-rodar a
 * cada render, reinstalando 4 listeners de `document` e **reiniciando a
 * contagem de inatividade**. Com isso o timeout de sessão deixava de ser
 * determinístico (ver F-10 em docs/audit/FRONTEND_AUDIT.md).
 *
 * `enqueueSnackbar` é estável no notistack v3 (o provider guarda o valor de
 * contexto no state), então este useMemo nunca invalida na prática.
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
