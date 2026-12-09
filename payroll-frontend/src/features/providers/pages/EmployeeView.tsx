import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { EmptyState } from 'src/shared/components/feedback'
import { useI18n } from 'src/i18n'

/**
 * Placeholder for `/employee/:id`.
 */
export default function EmployeeView() {
  const { t } = useI18n()

  return (
    <PageContainer maxWidth="md">
      <PageHeader title={t('providers.employeeView.title')} />
      <EmptyState
        title={t('providers.employeeView.underConstruction')}
        description={t('providers.employeeView.comingSoon')}
      />
    </PageContainer>
  )
}
