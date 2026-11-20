import type { RouteObject } from 'react-router'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/shared/components/PageHeader'
import { CitizenLayout } from '@/shared/layout/CitizenLayout'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

function CitizenHome() {
  const { t } = useTranslation('common')
  return (
    <div className="grid gap-4">
      <PageHeader title={t('citizen.welcome')} subtitle={t('citizen.intro')} />
      <div className="rounded-xl border border-line bg-surface p-6 text-muted">
        {t('placeholder.arrives', { phase: 'P3.1' })}
      </div>
    </div>
  )
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <CitizenLayout />,
    children: [
      { index: true, element: <CitizenHome /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
