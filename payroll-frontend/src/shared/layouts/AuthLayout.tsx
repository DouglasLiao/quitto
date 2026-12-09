import { Outlet } from 'react-router-dom'
import CssBaseline from '@mui/material/CssBaseline'
import { ThemeProvider } from '@mui/material/styles'
import { getTheme } from '@payroll/design-system'

/**
 * Tema fixo claro das telas de autenticação.
 *
 * Criado uma única vez no módulo, e não dentro do componente: `createTheme`
 * em cada render produziria um objeto novo a cada vez, invalidando a
 * memoização do emotion e re-renderizando toda a árvore sob o provider.
 */
const authTheme = getTheme('light')

/**
 * Casca das rotas públicas de autenticação (login, registro, recuperação de
 * senha), montada como rota sem `path` — uma *layout route* do react-router.
 *
 * **O que isto substitui:** `App.tsx` repetia
 * `<ThemeProvider theme={loginTheme}><CssBaseline /><Página /></ThemeProvider>`
 * em quatro rotas. Além da duplicação, cada rota montava seu próprio
 * `ThemeProvider`, de modo que navegar entre login e registro desmontava e
 * remontava o provider e o `CssBaseline`. Com a layout route o provider é
 * montado uma vez e persiste na navegação entre as quatro telas.
 *
 * Estas telas ignoram de propósito o tema claro/escuro do usuário
 * (`ThemeContextProvider`): são anteriores ao login, quando a preferência
 * ainda não foi carregada.
 */
export default function AuthLayout() {
  return (
    <ThemeProvider theme={authTheme}>
      <CssBaseline />
      <Outlet />
    </ThemeProvider>
  )
}
