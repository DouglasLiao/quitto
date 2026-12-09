import { CssBaseline, ThemeProvider, GlobalStyles } from '@mui/material'
import { getTheme } from '@payroll/design-system'
import LandingPage from './components/LandingPage'
// Outfit era baixada em 5 pesos e NUNCA aplicada: o tema nunca a
// referenciou (F-04). Trocada pela fonte que o design system declara.
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'

function App() {
  const landingTheme = getTheme('dark')

  return (
    <ThemeProvider theme={landingTheme}>
      <CssBaseline />
      <GlobalStyles
        styles={{
          '#root': {
            display: 'flex',
            flexDirection: 'column',
            minHeight: '100vh',
            width: '100%',
          },
        }}
      />
      <LandingPage />
    </ThemeProvider>
  )
}

export default App
