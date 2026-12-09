import Alert from '@mui/material/Alert'
import AlertTitle from '@mui/material/AlertTitle'
import Button from '@mui/material/Button'

export interface ErrorStateProps {
  /** Mensagem já tratada — use `extractApiError` na origem. */
  message: string
  title?: string
  /** Quando informado, exibe "Tentar novamente" (normalmente o `refetch`). */
  onRetry?: () => void
}

/**
 * Estado de erro de uma página ou seção.
 *
 * Substitui o `<Typography color="error">` solto que as páginas usavam: um
 * parágrafo vermelho não tem semântica de erro para leitores de tela, enquanto
 * `Alert severity="error"` carrega `role="alert"` e é anunciado.
 */
export function ErrorState({
  message,
  title = 'Não foi possível carregar',
  onRetry,
}: ErrorStateProps) {
  return (
    <Alert
      severity="error"
      action={
        onRetry && (
          <Button color="inherit" size="small" onClick={onRetry}>
            Tentar novamente
          </Button>
        )
      }
    >
      <AlertTitle>{title}</AlertTitle>
      {message}
    </Alert>
  )
}
