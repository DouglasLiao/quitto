import Container from '@mui/material/Container'
import type { Breakpoint } from '@mui/material/styles'
import type { ReactNode } from 'react'

export interface PageContainerProps {
  /** Maximum content width. `false` uses all available width. */
  maxWidth?: Breakpoint | false
  children: ReactNode
}

/**
 * Standard shell for an authenticated content page.
 *
 * Does not apply its own padding because `MainLayout`'s `<main>` already sets
 * `p: 3`, avoiding duplicated vertical spacing across pages.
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
