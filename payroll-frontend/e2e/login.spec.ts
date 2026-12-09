/**
 * E2E: authentication flow.
 *
 * Role and accessible-label selectors (getByRole / getByLabel) instead of CSS
 * (`input[type="email"]`). Besides being resilient to markup changes, they only
 * work if controls have accessible names — so tests fail when accessibility
 * regresses (F-07/F-17).
 *
 * Requires the full stack running (backend + dev server). Not run in frontend-ci.yml.
 */

import { test, expect } from '@playwright/test'

const ADMIN = { email: 'admin@techsolutions.com', password: 'password123' }

/** Fills and submits the login form. */
async function submitLogin(
  page: import('@playwright/test').Page,
  email: string,
  password: string
) {
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Senha').fill(password)
  await page.getByRole('button', { name: 'Entrar' }).click()
}

test.describe('Login Flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login')
  })

  test('signs in with valid credentials and leaves login screen', async ({
    page,
  }) => {
    await submitLogin(page, ADMIN.email, ADMIN.password)

    await page.waitForURL((url) => !url.pathname.includes('/login'), {
      timeout: 15_000,
    })

    expect(page.url()).not.toContain('/login')
    await expect(page.locator('body')).toContainText(
      /dashboard|folha|prestador|colaborador/i
    )
  })

  test('rejects invalid credentials and stays on login', async ({ page }) => {
    await submitLogin(page, 'wrong@example.com', 'wrongpassword')

    // Backend responds with the error envelope and the screen shows an Alert.
    // Waiting for the alert is deterministic; the previous waitForTimeout(2000)
    // made the test slow and flaky.
    const alert = page.getByRole('alert')
    await expect(alert).toBeVisible({ timeout: 15_000 })

    expect(page.url()).toContain('/login')
  })

  test('signs out via user menu', async ({ page }) => {
    await submitLogin(page, ADMIN.email, ADMIN.password)
    await page.waitForURL((url) => !url.pathname.includes('/login'), {
      timeout: 15_000,
    })

    // "Sair" lives inside the avatar menu in MainLayout.
    await page.getByRole('button', { name: /conta|perfil|usuário/i }).click()
    await page.getByRole('menuitem', { name: 'Sair' }).click()

    await page.waitForURL('**/login', { timeout: 15_000 })
    expect(page.url()).toContain('/login')
  })
})
