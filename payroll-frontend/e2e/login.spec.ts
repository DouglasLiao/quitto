/**
 * E2E: fluxo de autenticação.
 *
 * Seletores por papel e rótulo acessível (getByRole / getByLabel) em vez de
 * CSS (`input[type="email"]`). Além de serem resilientes a mudança de markup,
 * eles só funcionam se os controles tiverem nome acessível — então o teste
 * passa a falhar quando a acessibilidade regride (F-07/F-17).
 *
 * ⚠️ Exige o stack de pé (backend + dev server). Não roda no frontend-ci.yml.
 */

import { test, expect } from '@playwright/test'

const ADMIN = { email: 'admin@techsolutions.com', password: 'password123' }

/** Preenche e envia o formulário de login. */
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

  test('entra com credenciais válidas e sai da tela de login', async ({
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

  test('recusa credenciais inválidas e permanece no login', async ({
    page,
  }) => {
    await submitLogin(page, 'wrong@example.com', 'wrongpassword')

    // O backend responde com o envelope de erro e a tela mostra um Alert.
    // Esperar pelo alert é determinístico; o waitForTimeout(2000) que havia
    // aqui antes tornava o teste lento e intermitente.
    const alert = page.getByRole('alert')
    await expect(alert).toBeVisible({ timeout: 15_000 })

    expect(page.url()).toContain('/login')
  })

  test('sai da sessão pelo menu do usuário', async ({ page }) => {
    await submitLogin(page, ADMIN.email, ADMIN.password)
    await page.waitForURL((url) => !url.pathname.includes('/login'), {
      timeout: 15_000,
    })

    // O "Sair" vive dentro do menu do avatar no MainLayout.
    await page.getByRole('button', { name: /conta|perfil|usuário/i }).click()
    await page.getByRole('menuitem', { name: 'Sair' }).click()

    await page.waitForURL('**/login', { timeout: 15_000 })
    expect(page.url()).toContain('/login')
  })
})
