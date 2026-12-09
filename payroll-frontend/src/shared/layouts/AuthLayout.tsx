import { Outlet } from 'react-router-dom'
import CssBaseline from '@mui/material/CssBaseline'
import { ThemeProvider } from '@mui/material/styles'
import { getTheme } from '@payroll/design-system'

/**
 * Fixed light theme for authentication screens.
 *
 * Created once at module scope instead of inside the component so Emotion
 * memoization is not invalidated on every render.
 */
const authTheme = getTheme('light')

/**
 * Shell for public authentication routes (login, register, password recovery),
 * mounted as a pathless layout route in react-router so ThemeProvider and
 * CssBaseline persist across navigation between those screens.
 *
 * These screens intentionally ignore the user's light/dark theme preference
 * (`ThemeContextProvider`) because they render before login.
 */
export default function AuthLayout() {
  return (
    <ThemeProvider theme={authTheme}>
      <CssBaseline />
      <Outlet />
    </ThemeProvider>
  )
}
