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
 * Primeiros testes de componente do projeto — até aqui a suíte cobria apenas
 * funções puras. Estas primitivas são consumidas por 14 páginas, então uma
 * regressão aqui aparece em toda a aplicação de uma vez.
 *
 * As asserções usam papéis acessíveis (`getByRole`) em vez de classes ou
 * estrutura de DOM: é o que o usuário de leitor de tela percebe, e não quebra
 * quando o MUI muda a árvore interna de um componente.
 */
describe('PageHeader', () => {
  it('expõe o título como o único h1 da página', () => {
    render(<PageHeader title="Folhas de Pagamento" />)

    // `variant="h4"` renderiza <h4> por padrão; a casca força o nível 1 para
    // que a hierarquia de títulos não comece no meio.
    const heading = screen.getByRole('heading', { level: 1 })
    expect(heading).toHaveTextContent('Folhas de Pagamento')
  })

  it('renderiza o subtítulo quando informado', () => {
    render(<PageHeader title="Relatórios" subtitle="Consolidados do mês" />)

    expect(screen.getByText('Consolidados do mês')).toBeInTheDocument()
  })

  it('não renderiza subtítulo quando ausente', () => {
    const { container } = render(<PageHeader title="Configurações" />)

    // Só o título deve existir como texto do cabeçalho.
    expect(container.textContent).toBe('Configurações')
  })

  it('renderiza as ações recebidas', () => {
    render(
      <PageHeader
        title="Colaboradores"
        actions={<button type="button">Adicionar</button>}
      />
    )

    expect(
      screen.getByRole('button', { name: 'Adicionar' })
    ).toBeInTheDocument()
  })

  it('mostra "Voltar" só quando onBack é passado, e dispara o handler', async () => {
    const onBack = vi.fn()
    const { rerender } = render(<PageHeader title="Assinatura" />)

    expect(screen.queryByRole('button', { name: /voltar/i })).toBeNull()

    rerender(<PageHeader title="Assinatura" onBack={onBack} />)
    await userEvent.click(screen.getByRole('button', { name: /voltar/i }))

    expect(onBack).toHaveBeenCalledTimes(1)
  })

  it('aceita um rótulo customizado no botão voltar', () => {
    render(
      <PageHeader
        title="Assinatura"
        onBack={() => {}}
        backLabel="Voltar para Empresas"
      />
    )

    expect(
      screen.getByRole('button', { name: 'Voltar para Empresas' })
    ).toBeInTheDocument()
  })
})

describe('PageContainer', () => {
  it('renderiza o conteúdo recebido', () => {
    render(
      <PageContainer>
        <p>conteúdo da página</p>
      </PageContainer>
    )

    expect(screen.getByText('conteúdo da página')).toBeInTheDocument()
  })
})

describe('LoadingState', () => {
  it('anuncia o carregamento via role="status"', () => {
    render(<LoadingState />)

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('nomeia a barra de progresso com o rótulo informado (WCAG 4.1.2)', () => {
    render(<LoadingState label="Carregando folhas de pagamento" />)

    expect(
      screen.getByRole('progressbar', {
        name: 'Carregando folhas de pagamento',
      })
    ).toBeInTheDocument()
  })
})

describe('ErrorState', () => {
  it('usa role="alert" para que o erro seja anunciado', () => {
    render(<ErrorState message="Empresa não encontrada." />)

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Empresa não encontrada.')
    expect(alert).toHaveTextContent('Não foi possível carregar')
  })

  it('omite "Tentar novamente" quando não há onRetry', () => {
    render(<ErrorState message="Falhou." />)

    expect(screen.queryByRole('button')).toBeNull()
  })

  it('chama onRetry no clique', async () => {
    const onRetry = vi.fn()
    render(<ErrorState message="Falhou." onRetry={onRetry} />)

    await userEvent.click(
      screen.getByRole('button', { name: /tentar novamente/i })
    )

    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})

describe('EmptyState', () => {
  it('mostra título, descrição e ação', () => {
    render(
      <EmptyState
        title="Nenhuma folha encontrada"
        description="Ajuste os filtros."
        action={<button type="button">Nova folha</button>}
      />
    )

    expect(screen.getByText('Nenhuma folha encontrada')).toBeInTheDocument()
    expect(screen.getByText('Ajuste os filtros.')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Nova folha' })
    ).toBeInTheDocument()
  })
})
