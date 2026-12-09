import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import {
  LoadingState,
  ErrorState,
  EmptyState,
} from 'src/shared/components/feedback'

/**
 * First component tests in the project — previously the suite only covered pure
 * functions. These primitives are consumed by 14 pages, so a regression here
 * affects the entire application at once.
 *
 * Assertions use accessible roles (`getByRole`) instead of classes or DOM
 * structure: this matches what screen reader users perceive and does not break
 * when MUI changes internal component trees.
 */
describe('PageHeader', () => {
  it('exposes the title as the only h1 on the page', () => {
    render(<PageHeader title="Payrolls" />)

    // `variant="h4"` renders <h4> by default; the shell forces level 1 so
    // heading hierarchy does not start in the middle.
    const heading = screen.getByRole('heading', { level: 1 })
    expect(heading).toHaveTextContent('Payrolls')
  })

  it('renders subtitle when provided', () => {
    render(<PageHeader title="Reports" subtitle="Monthly consolidated" />)

    expect(screen.getByText('Monthly consolidated')).toBeInTheDocument()
  })

  it('does not render subtitle when omitted', () => {
    const { container } = render(<PageHeader title="Settings" />)

    // Only the title should exist as header text.
    expect(container.textContent).toBe('Settings')
  })

  it('renders provided actions', () => {
    render(
      <PageHeader
        title="Providers"
        actions={<button type="button">Add</button>}
      />
    )

    expect(screen.getByRole('button', { name: 'Add' })).toBeInTheDocument()
  })

  it('shows "Voltar" only when onBack is passed, and fires handler', async () => {
    const onBack = vi.fn()
    const { rerender } = render(<PageHeader title="Subscription" />)

    expect(screen.queryByRole('button', { name: /voltar/i })).toBeNull()

    rerender(<PageHeader title="Subscription" onBack={onBack} />)
    await userEvent.click(screen.getByRole('button', { name: /voltar/i }))

    expect(onBack).toHaveBeenCalledTimes(1)
  })

  it('accepts a custom label on the back button', () => {
    render(
      <PageHeader
        title="Subscription"
        onBack={() => {}}
        backLabel="Back to Companies"
      />
    )

    expect(
      screen.getByRole('button', { name: 'Back to Companies' })
    ).toBeInTheDocument()
  })
})

describe('PageContainer', () => {
  it('renders provided content', () => {
    render(
      <PageContainer>
        <p>page content</p>
      </PageContainer>
    )

    expect(screen.getByText('page content')).toBeInTheDocument()
  })
})

describe('LoadingState', () => {
  it('announces loading via role="status"', () => {
    render(<LoadingState />)

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('labels progressbar with provided label (WCAG 4.1.2)', () => {
    render(<LoadingState label="Loading payrolls" />)

    expect(
      screen.getByRole('progressbar', {
        name: 'Loading payrolls',
      })
    ).toBeInTheDocument()
  })
})

describe('ErrorState', () => {
  it('uses role="alert" so error is announced', () => {
    render(<ErrorState message="Company not found." />)

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Company not found.')
    expect(alert).toHaveTextContent('Não foi possível carregar')
  })

  it('omits retry button when onRetry is absent', () => {
    render(<ErrorState message="Failed." />)

    expect(screen.queryByRole('button')).toBeNull()
  })

  it('calls onRetry on click', async () => {
    const onRetry = vi.fn()
    render(<ErrorState message="Failed." onRetry={onRetry} />)

    await userEvent.click(
      screen.getByRole('button', { name: /tentar novamente/i })
    )

    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})

describe('EmptyState', () => {
  it('shows title, description, and action', () => {
    render(
      <EmptyState
        title="No payrolls found"
        description="Adjust filters."
        action={<button type="button">New payroll</button>}
      />
    )

    expect(screen.getByText('No payrolls found')).toBeInTheDocument()
    expect(screen.getByText('Adjust filters.')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'New payroll' })
    ).toBeInTheDocument()
  })
})
