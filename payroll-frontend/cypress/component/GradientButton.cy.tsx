import GradientButton from 'src/shared/components/auth/GradientButton'

describe('<GradientButton />', () => {
  it('renders its label as a button', () => {
    cy.mount(<GradientButton>Entrar</GradientButton>)
    cy.contains('button', 'Entrar').should('be.visible')
  })

  it('fires onClick when pressed', () => {
    const onClick = cy.stub().as('onClick')
    cy.mount(<GradientButton onClick={onClick}>Salvar</GradientButton>)
    cy.contains('button', 'Salvar').click()
    cy.get('@onClick').should('have.been.calledOnce')
  })

  it('is disabled when the disabled prop is set', () => {
    cy.mount(<GradientButton disabled>Enviar</GradientButton>)
    cy.contains('button', 'Enviar').should('be.disabled')
  })
})
