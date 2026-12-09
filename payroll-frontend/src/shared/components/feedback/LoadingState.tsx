import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'

export interface LoadingStateProps {
  /**
   * Texto lido por leitores de tela. Descreva o que está carregando
   * ("Carregando folhas de pagamento") em vez de aceitar o padrão genérico.
   */
  label?: string
  /** Altura mínima da área. Use `false` em blocos pequenos, dentro de cards. */
  minHeight?: number | false
}

/**
 * Estado de carregamento de uma página ou seção.
 *
 * **Acessibilidade:** o `CircularProgress` sozinho não anuncia nada — é um
 * `<span>` com `role="progressbar"` sem nome. O wrapper com `role="status"` e
 * `aria-live="polite"` faz o leitor de tela anunciar o rótulo quando o estado
 * entra em tela, e o `aria-label` nomeia a barra de progresso (WCAG 4.1.2).
 */
export function LoadingState({
  label = 'Carregando…',
  minHeight = 240,
}: LoadingStateProps) {
  return (
    <Box
      role="status"
      aria-live="polite"
      sx={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        py: 6,
        ...(minHeight !== false && { minHeight }),
      }}
    >
      <CircularProgress aria-label={label} />
    </Box>
  )
}
