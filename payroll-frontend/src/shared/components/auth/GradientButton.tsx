import type { ElementType } from 'react'
import Button, { type ButtonProps } from '@mui/material/Button'

type GradientButtonProps = ButtonProps & {
  /** Render as another element (e.g. react-router Link). */
  component?: ElementType
  to?: string
}

/**
 * Primary CTA used across the auth pages: a contained button with the
 * brand gradient and an inverted-gradient hover. Forwards every Button prop
 * (including polymorphic `component`/`to`) and merges any caller `sx` on top,
 * so per-use spacing/typography still comes from the call site.
 */
export default function GradientButton({ sx, ...props }: GradientButtonProps) {
  return (
    <Button
      {...props}
      sx={[
        (theme) => ({
          textTransform: 'none',
          background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
          '&:hover': {
            background: `linear-gradient(135deg, ${theme.palette.primary.dark} 0%, ${theme.palette.primary.main} 100%)`,
          },
        }),
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  )
}
