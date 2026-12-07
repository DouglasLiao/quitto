// Cypress component-testing support file.
// Registers the `cy.mount` command backed by Cypress's React adapter.
import { mount } from 'cypress/react'

import './commands'

Cypress.Commands.add('mount', mount)

declare global {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace Cypress {
    interface Chainable {
      mount: typeof mount
    }
  }
}
