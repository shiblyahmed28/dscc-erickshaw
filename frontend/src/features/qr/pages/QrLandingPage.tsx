import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Navigate, useParams } from 'react-router'
import { apiFetch } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'

interface Resolved {
  result: 'OK' | 'CITIZEN'
  path?: string
}

/** `/q/:token` (officer app): a scanned plate or card QR. The app has already asked for the login;
 * staff with `profile.view_via_qr` go straight to the vehicle or owner profile; a citizen sees only
 * a neutral note; an unknown or revoked code says "not found" (R2.2, ADR-R-004). */
// a plain link leaves this app, so it carries the deployment prefix itself
const BASE_PREFIX = (import.meta.env.VITE_BASE_PATH ?? '').replace(/\/+$/, '')

export default function QrLandingPage() {
  const { token = '' } = useParams<{ token: string }>()
  const { t } = useTranslation('profiles')
  const q = useQuery({
    queryKey: ['qr', token],
    queryFn: () => apiFetch<Resolved>(`/qr/${encodeURIComponent(token)}/resolve/`),
    retry: false,
    staleTime: 0,
  })
  if (q.isLoading) return <LoadingState />
  if (q.data?.result === 'OK' && q.data.path) return <Navigate to={q.data.path} replace />
  const status = q.error instanceof ApiError ? q.error.status : 0
  const key =
    q.data?.result === 'CITIZEN'
      ? 'citizen'
      : status === 403
        ? 'notAllowed'
        : status === 429
          ? 'tooMany'
          : 'notFound'
  return (
    <div className="grid gap-3" data-testid="qr-landing">
      <PageHeader title={t(`qr.${key}.title`)} subtitle={t(`qr.${key}.body`)} />
      {key === 'citizen' ? (
        <a className="font-semibold" href={`${BASE_PREFIX}/citizen/`}>
          {t('qr.citizen.link')}
        </a>
      ) : null}
    </div>
  )
}
