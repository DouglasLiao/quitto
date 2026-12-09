import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import AuthLayout from 'src/shared/layouts/AuthLayout'

/**
 * `AuthLayout` replaced four repeated `ThemeProvider` wrappers in `App.tsx`
 * with a single pathless layout route. Routing is the riskiest part of the
 * change: if the nested route fails to resolve, all four auth screens become
 * unreachable. These tests lock that behavior down.
 */
describe('AuthLayout', () => {
  it('renders child route through Outlet', () => {
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<p>login screen</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    expect(screen.getByText('login screen')).toBeInTheDocument()
  })

  it('resolves each of the four public authentication routes', () => {
    const routes = [
      '/login',
      '/register',
      '/forgot-password',
      '/reset-password',
    ] as const

    for (const route of routes) {
      const { unmount } = render(
        <MemoryRouter initialEntries={[route]}>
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

      expect(
        screen.getByText(route.replace('/', '').split('-')[0])
      ).toBeTruthy()
      unmount()
    }
  })

  it('applies fixed light theme, ignoring user preference', () => {
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<p>login</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    // Light theme CssBaseline paints body with `background.default`, which in
    // light mode is slate[50] = #F8FAFC. If layout mounted the dark theme (or
    // no theme), this color would differ.
    //
    // These screens precede login, before the user theme preference is loaded,
    // so the theme here is fixed.
    expect(getComputedStyle(document.body).backgroundColor).toBe(
      'rgb(248, 250, 252)'
    )
  })
})
