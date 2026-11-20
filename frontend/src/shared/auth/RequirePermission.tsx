import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { ForbiddenPage } from '@/shared/pages/ErrorPages'
import { useAccess } from './useAccess'

/** Route guard: the 403 page unless the user holds the permission. */
export function RequirePermission({
  perm,
  children,
}: {
  /** One code, or several of which any one is enough. */
  perm: string | string[]
  children: ReactNode
}) {
  const access = useAccess()
  const { t } = useTranslation('common')
  if (access.hasAny(...(Array.isArray(perm) ? perm : [perm]))) return <>{children}</>
  if (access.isError) return <ErrorState message={t('state.error')} />
  if (!access.ready) return <LoadingState />
  return <ForbiddenPage />
}
