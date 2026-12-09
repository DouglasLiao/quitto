import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { EmptyState } from 'src/shared/components/feedback'

/**
 * Placeholder da rota `/employee/:id`.
 *
 * Estava declarado inline em `App.tsx` como
 * `const EmployeeView = () => <div>Employee View (Coming Soon)</div>` — fora da
 * convenção de páginas, em inglês e sem a casca padrão. Movido para cá sem
 * ganhar funcionalidade: continua sendo um placeholder.
 */
export default function EmployeeView() {
  return (
    <PageContainer maxWidth="md">
      <PageHeader title="Colaborador" />
      <EmptyState
        title="Tela em construção"
        description="A visualização individual do colaborador ainda não está disponível."
      />
    </PageContainer>
  )
}
