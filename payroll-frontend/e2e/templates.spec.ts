/**
 * E2E: gerenciador de templates de cálculo (SUPER_ADMIN).
 *
 * ⚠️ Este spec estava quebrado antes de qualquer refatoração, por três
 * motivos independentes — todos corrigidos aqui:
 *
 *  1. Navegava para `/templates`, rota que NÃO EXISTE. A real é
 *     `/super-admin/configs` (App.tsx). A rota inexistente caía no catch-all
 *     `<Navigate to="/" replace />`.
 *  2. Preenchia `input[name="email"]` / `input[name="password"]`, mas os
 *     campos do LoginPage não têm atributo `name` — o seletor não casava com
 *     nada e o teste falhava na primeira linha.
 *  3. Esperava `**\/companies` após o login, enquanto o SUPER_ADMIN cai em
 *     `/super-admin/dashboard`.
 *
 * ⚠️ NÃO FOI POSSÍVEL EXECUTAR: exige backend + dev server de pé e um usuário
 * SUPER_ADMIN semeado. As credenciais abaixo continuam sendo as do spec
 * original e podem não existir na base. Validar antes de confiar neste teste.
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

  test('mostra o template padrão com badge e ações restritas', async ({
    page,
  }) => {
    const defaultBadge = page.getByText('Padrão', { exact: true }).first()
    await expect(defaultBadge).toBeVisible({ timeout: 15_000 })

    const defaultRow = page.getByRole('row').filter({ has: defaultBadge })

    // Os botões agora têm nome acessível (aria-label), então o teste descreve
    // a intenção em vez de depender de `button[title=...]`.
    const viewBtn = defaultRow.getByRole('button', { name: /^Visualizar/ })
    await expect(viewBtn).toBeVisible()
    await expect(viewBtn).toBeEnabled()

    const deleteBtn = defaultRow.getByRole('button', { name: /^Excluir/ })
    await expect(deleteBtn).toBeVisible()
    await expect(deleteBtn).toBeDisabled()
  })
})
