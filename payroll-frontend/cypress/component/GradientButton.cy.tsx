import GradientButton from 'src/shared/components/auth/GradientButton'

describe('<GradientButton />', () => {
  it('renders its label as a button', () => {
    cy.mount(<GradientButton>Sign In</GradientButton>)
    cy.contains('button', 'Sign In').should('be.visible')
  })

  it('fires onClick when pressed', () => {
    const onClick = cy.stub().as('onClick')
    cy.mount(<GradientButton onClick={onClick}>Save</GradientButton>)
    cy.contains('button', 'Save').click()
    cy.get('@onClick').should('have.been.calledOnce')
  })

  it('is disabled when the disabled prop is set', () => {
    cy.mount(<GradientButton disabled>Submit</GradientButton>)
    cy.contains('button', 'Submit').should('be.disabled')
  })
})
