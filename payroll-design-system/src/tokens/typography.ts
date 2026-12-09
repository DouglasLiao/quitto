/**
 * Design tokens — tipografia.
 *
 * ⚠️ DECISÃO QUE PRECISA DE CONFIRMAÇÃO DO DONO DO PRODUTO.
 *
 * Antes da refatoração a identidade tipográfica não existia na prática
 * (F-04 em docs/audit/FRONTEND_AUDIT.md):
 *
 *   • o tema declarava `'Inter', 'Public Sans', 'Roboto', sans-serif`, mas
 *     NENHUMA dessas fontes era carregada em `payroll-frontend` — sem <link>,
 *     sem @font-face, sem @fontsource. O navegador caía no sans-serif do SO,
 *     então o app parecia diferente em Windows, macOS e Linux;
 *   • `payroll-landing-page` baixava 5 pesos de **Outfit**, uma fonte que o
 *     tema nunca referenciava — download puro, sem efeito.
 *
 * Ou seja: nem Inter nem Outfit renderizavam. Não havia "identidade atual" a
 * preservar, então escolher uma era inevitável.
 *
 * **Escolhi Inter**, porque é o que o design system declara — e o design
 * system é a fonte de verdade. Agora ela é de fato carregada (@fontsource/inter,
 * self-hosted: sem request a terceiros, funciona offline e no Docker).
 *
 * **Para trocar para Outfit** (ou qualquer outra), mude SÓ a constante abaixo e
 * o import de @fontsource no entrypoint de cada app. Nenhum componente
 * referencia família de fonte diretamente.
 */

export const fontFamily =
  "'Inter', 'Public Sans', 'Roboto', 'Helvetica', 'Arial', sans-serif"

/** Pesos usados pelo tema; devem existir nos arquivos @fontsource importados. */
export const fontWeight = {
  regular: 400,
  medium: 500,
  semibold: 600,
  bold: 700,
} as const

/**
 * Escala tipográfica (rem). Os valores são os que já estavam em `theme.ts` —
 * preservados para não alterar o layout existente.
 */
export const fontSize = {
  h1: '2.5rem',
  h2: '2rem',
  h3: '1.75rem',
  h4: '1.5rem',
  h5: '1.25rem',
  h6: '1rem',
  subtitle1: '0.875rem',
  subtitle2: '0.75rem',
} as const
