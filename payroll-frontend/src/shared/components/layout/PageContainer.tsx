import Container from '@mui/material/Container'
import type { Breakpoint } from '@mui/material/styles'
import type { ReactNode } from 'react'

export interface PageContainerProps {
  /** Largura máxima do conteúdo. `false` ocupa toda a área disponível. */
  maxWidth?: Breakpoint | false
  children: ReactNode
}

/**
 * Casca padrão de uma página de conteúdo autenticada.
 *
 * **Por que não aplica padding próprio:** o `<main>` de `MainLayout` já define
 * `p: 3`. As páginas que somavam `py: 2` ou `py: 4` por conta própria ficavam
 * com espaçamento vertical duplicado — e diferente entre si. Por isso aqui vai
 * `disableGutters`: o padding do layout é a única fonte de recuo.
 *
 * Antes desta casca as páginas tinham quatro raízes distintas: `<Box>`,
 * `<Box sx={{ maxWidth: '100%', width: '100%' }}>`, `<Container maxWidth="xl">`
 * e `<Container maxWidth="lg">`.
 */
export function PageContainer({
  maxWidth = 'xl',
  children,
}: PageContainerProps) {
  return (
    <Container disableGutters maxWidth={maxWidth} sx={{ width: '100%' }}>
      {children}
    </Container>
  )
}
