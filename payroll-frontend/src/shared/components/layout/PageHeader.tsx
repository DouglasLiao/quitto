import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import type { ReactNode } from 'react'

export interface PageHeaderProps {
  title: string
  /** Linha de apoio sob o título. */
  subtitle?: string
  /** Ações alinhadas à direita do título: botões, seletores, filtros. */
  actions?: ReactNode
  /**
   * Em páginas de detalhe, exibe "Voltar" acima do título. Sem isso, cada
   * página de detalhe montava seu próprio botão em um layout diferente.
   */
  onBack?: () => void
  backLabel?: string
}

/**
 * Cabeçalho padrão de página: título, subtítulo opcional e área de ações.
 *
 * **`component="h1"`:** `variant="h4"` renderiza `<h4>` por padrão, de modo que
 * nenhuma página tinha um `<h1>` — a hierarquia de títulos começava no nível 4.
 * Aqui o nível semântico é fixado em `h1` (um por página) sem alterar o
 * tamanho visual, que continua vindo do variant `h4` do tema.
 *
 * O peso também vem do tema (`h4` = semibold). As páginas divergiam: cinco
 * passavam `fontWeight="bold"`, quatro não passavam nada.
 */
export function PageHeader({
  title,
  subtitle,
  actions,
  onBack,
  backLabel = 'Voltar',
}: PageHeaderProps) {
  return (
    <Box sx={{ mb: 3 }}>
      {onBack && (
        <Button
          startIcon={<ArrowBackIcon />}
          onClick={onBack}
          sx={{ mb: 1, ml: -1 }}
        >
          {backLabel}
        </Button>
      )}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 2,
        }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {title}
          </Typography>
          {subtitle && (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {subtitle}
            </Typography>
          )}
        </Box>
        {actions && (
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: 1,
            }}
          >
            {actions}
          </Box>
        )}
      </Box>
    </Box>
  )
}
