import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'

export interface EmptyStateProps {
  /** O que não existe, na voz do domínio: "Nenhuma folha encontrada". */
  title: string
  /** Como sair do estado vazio: "Ajuste os filtros ou crie uma nova folha." */
  description?: string
  /** Ação principal, quando houver uma saída óbvia. */
  action?: ReactNode
}

/** Estado vazio de uma listagem ou seção, com uma saída sugerida. */
export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <Box sx={{ textAlign: 'center', py: 6, px: 2 }}>
      <Typography variant="subtitle1" component="p">
        {title}
      </Typography>
      {description && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          {description}
        </Typography>
      )}
      {action && <Box sx={{ mt: 2 }}>{action}</Box>}
    </Box>
  )
}
