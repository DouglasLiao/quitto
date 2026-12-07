import type { ReactNode } from 'react'
import {
  Box,
  Card,
  Container,
  Fade,
  useTheme,
  alpha,
  type Breakpoint,
} from '@mui/material'

interface AuthCardProps {
  children: ReactNode
  /** Container max width. Defaults to 'sm'. */
  maxWidth?: Breakpoint
}

/**
 * Shared chrome for the auth pages (register, forgot/reset password):
 * a full-height gradient background with a soft radial highlight, centering a
 * blurred translucent Card. Page-specific content is the children.
 */
export default function AuthCard({ children, maxWidth = 'sm' }: AuthCardProps) {
  const theme = useTheme()

  return (
    <Box
      sx={{
        width: '100%',
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
        position: 'relative',
        '&::before': {
          content: '""',
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: `radial-gradient(circle at 20% 50%, ${alpha(theme.palette.common.white, 0.1)} 0%, transparent 50%)`,
        },
      }}
    >
      <Container maxWidth={maxWidth} sx={{ position: 'relative', zIndex: 1 }}>
        <Fade in timeout={800}>
          <Card
            sx={{
              p: 4,
              backdropFilter: 'blur(10px)',
              backgroundColor: alpha(theme.palette.background.paper, 0.95),
              boxShadow: `0 8px 32px ${alpha(theme.palette.common.black, 0.1)}`,
              borderRadius: 3,
            }}
          >
            {children}
          </Card>
        </Fade>
      </Container>
    </Box>
  )
}
