import { defineConfig } from 'cypress'

// Native ESM config (.mjs): the frontend package is `"type": "module"`, so a
// `.ts` config would be loaded as ESM but transpiled to CommonJS by ts-node
// ("exports is not defined in ES module scope"). Plain ESM sidesteps that.
export default defineConfig({
  component: {
    devServer: {
      framework: 'react',
      bundler: 'vite',
    },
    // Specs live outside src/ so the app's `tsc -b` build never type-checks them.
    specPattern: 'cypress/component/**/*.cy.{ts,tsx}',
    supportFile: 'cypress/support/component.ts',
    indexHtmlFile: 'cypress/support/component-index.html',
  },
})
