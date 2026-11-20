import { useParams, type RouteObject } from 'react-router'
import { useTranslation } from 'react-i18next'
import { VerifyLayout } from '@/shared/layout/VerifyLayout'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

function VerifyPage() {
  const { t } = useTranslation('common')
  const { token } = useParams()
  return (
    <div className="grid gap-2">
      <p className="m-0 text-sm text-muted">{t('verify.token')}</p>
      <p className="m-0 font-mono break-all">{token}</p>
      <p className="m-0 text-sm text-muted">{t('placeholder.arrives', { phase: 'P6.1' })}</p>
    </div>
  )
}

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <VerifyLayout />,
    children: [
      { path: ':token', element: <VerifyPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
