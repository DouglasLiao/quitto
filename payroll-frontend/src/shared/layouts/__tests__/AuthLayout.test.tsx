import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import AuthLayout from 'src/shared/layouts/AuthLayout'

/**
 * `AuthLayout` substituiu quatro `ThemeProvider` repetidos em `App.tsx` por uma
 * única *layout route* sem `path`. Roteamento é a parte mais arriscada da
 * mudança: se a rota aninhada não resolver, as quatro telas de autenticação
 * ficam inacessíveis. Estes testes travam exatamente isso.
 */
describe('AuthLayout', () => {
  it('renderiza a rota filha através do Outlet', () => {
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<p>tela de login</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    expect(screen.getByText('tela de login')).toBeInTheDocument()
  })

  it('resolve cada uma das quatro rotas públicas de autenticação', () => {
    const rotas = [
      '/login',
      '/register',
      '/forgot-password',
      '/reset-password',
    ] as const

    for (const rota of rotas) {
      const { unmount } = render(
        <MemoryRouter initialEntries={[rota]}>
          <Routes>
            <Route element={<AuthLayout />}>
              <Route path="/login" element={<p>login</p>} />
              <Route path="/register" element={<p>register</p>} />
              <Route path="/forgot-password" element={<p>forgot</p>} />
              <Route path="/reset-password" element={<p>reset</p>} />
            </Route>
          </Routes>
        </MemoryRouter>
      )

      expect(screen.getByText(rota.replace('/', '').split('-')[0])).toBeTruthy()
      unmount()
    }
  })

  it('aplica o tema claro fixo, ignorando a preferência do usuário', () => {
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<p>login</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    // O CssBaseline do tema claro pinta o body com `background.default`, que
    // no modo claro é slate[50] = #F8FAFC. Se o layout montasse o tema escuro
    // (ou nenhum tema), esta cor seria outra.
    //
    // Estas telas são anteriores ao login, quando a preferência de tema do
    // usuário ainda não foi carregada — por isso o tema aqui é fixo.
    expect(getComputedStyle(document.body).backgroundColor).toBe(
      'rgb(248, 250, 252)'
    )
  })
})
