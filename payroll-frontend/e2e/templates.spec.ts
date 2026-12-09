/**
 * E2E: calculation templates manager (SUPER_ADMIN).
 *
 * This spec was previously broken for three independent reasons — all fixed here:
 *
 *  1. Navigated to `/templates`, which DOES NOT EXIST. The actual route is
 *     `/super-admin/configs` (App.tsx). The nonexistent route fell into the
 *     catch-all `<Navigate to="/" replace />`.
 *  2. Filled `input[name="email"]` / `input[name="password"]`, but LoginPage
 *     fields have no `name` attribute — the selector matched nothing and failed
 *     on the first line.
 *  3. Expected `**\/companies` after login, whereas SUPER_ADMIN lands on
 *     `/super-admin/dashboard`.
 *
 * NOT RUN HERE: requires backend + dev server running and a seeded SUPER_ADMIN
 * user. The credentials below remain from the original spec and may not exist
 * in the database. Validate before relying on this test.
 */

import { test, expect } from '@playwright/test'

const SUPER_ADMIN = { email: 'super@admin.com', password: 'admin123' }

test.describe('Math Templates Manager E2E', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('Email').fill(SUPER_ADMIN.email)
    await page.getByLabel('Senha').fill(SUPER_ADMIN.password)
    await page.getByRole('button', { name: 'Entrar' }).click()

    await page.waitForURL('**/super-admin/**', { timeout: 15_000 })
    await page.goto('/super-admin/configs')
  })

  test('shows default template with badge and restricted actions', async ({
    page,
  }) => {
    const defaultBadge = page.getByText('Padrão', { exact: true }).first()
    await expect(defaultBadge).toBeVisible({ timeout: 15_000 })

    const defaultRow = page.getByRole('row').filter({ has: defaultBadge })

    // Buttons now have accessible names (aria-label), so the test describes
    // intent instead of relying on `button[title=...]`.
    const viewBtn = defaultRow.getByRole('button', { name: /^Visualizar/ })
    await expect(viewBtn).toBeVisible()
    await expect(viewBtn).toBeEnabled()

    const deleteBtn = defaultRow.getByRole('button', { name: /^Excluir/ })
    await expect(deleteBtn).toBeVisible()
    await expect(deleteBtn).toBeDisabled()
  })
})
