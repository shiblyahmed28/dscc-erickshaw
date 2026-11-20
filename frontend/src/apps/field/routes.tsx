import type { RouteObject } from 'react-router'
import { useTranslation } from 'react-i18next'
import { ScanLine } from 'lucide-react'
import { FieldLayout } from '@/shared/layout/FieldLayout'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

function ScanScreen() {
  const { t } = useTranslation('common')
  return (
    <div className="grid flex-1 place-items-center gap-4 text-center">
      <ScanLine aria-hidden className="size-24 text-brand" />
      <h2 className="m-0 text-2xl font-semibold">{t('field.scanTitle')}</h2>
      <p className="m-0 text-muted">{t('field.scanHint')}</p>
      <p className="m-0 text-sm text-muted">{t('placeholder.arrives', { phase: 'P6.1' })}</p>
    </div>
  )
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <FieldLayout />,
    children: [
      { index: true, element: <ScanScreen /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
