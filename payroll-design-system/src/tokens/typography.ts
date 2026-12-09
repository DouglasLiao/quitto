/**
 * Design tokens — typography.
 *
 * DECISION REQUIRING PRODUCT OWNER CONFIRMATION.
 *
 * Before refactoring, typographic identity did not exist in practice
 * (finding F-04 of the 2026-12 frontend audit):
 *
 *   • the theme declared `'Inter', 'Public Sans', 'Roboto', sans-serif`, but
 *     NONE of those fonts were loaded in `payroll-frontend` — no <link>, no
 *     @font-face, no @fontsource. The browser fell back to the OS sans-serif,
 *     so the app looked different on Windows, macOS, and Linux;
 *   • `payroll-landing-page` downloaded 5 weights of **Outfit**, a font the
 *     theme never referenced — pure download with no effect.
 *
 * Thus neither Inter nor Outfit was actually rendering. There was no "current
 * identity" to preserve, so choosing one was unavoidable.
 *
 * **Inter was chosen** because it is what the design system declares — and the
 * design system is the source of truth. Now it is actually loaded
 * (@fontsource/inter, self-hosted: no third-party requests, works offline and
 * in Docker).
 *
 * **To switch to Outfit** (or any other), change ONLY the constant below and
 * the @fontsource import in each app's entrypoint. No component references a
 * font family directly.
 */

export const fontFamily =
  "'Inter', 'Public Sans', 'Roboto', 'Helvetica', 'Arial', sans-serif"

/** Weights used by the theme; must exist in the imported @fontsource files. */
export const fontWeight = {
  regular: 400,
  medium: 500,
  semibold: 600,
  bold: 700,
} as const

/**
 * Typographic scale (rem). Values match `theme.ts` — preserved to avoid
 * altering existing layout.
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
