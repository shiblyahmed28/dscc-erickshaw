import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/shared/components/PageHeader'
import { LoginEventsTable } from '@/features/iam/components/LoginEventsTable'

export default function LoginEventsPage() {
  const { t } = useTranslation('iam')
  return (
    <div className="grid gap-4">
      <PageHeader title={t('loginEvents.title')} subtitle={t('loginEvents.subtitle')} />
      <LoginEventsTable />
    </div>
  )
}
