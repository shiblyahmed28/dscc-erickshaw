import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { isApiError } from '@/shared/api/errors'
import { ActAsGate } from '@/shared/actAs/ActAs'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { usePortalMe } from '../api/portalApi'

/** The portal belongs to one manufacturer: anyone else (DSCC or police staff, even an administrator
 * who holds every permission) is refused by the API, so say so instead of a generic error. The
 * super administrator first chooses the manufacturer they act as (ADR-W-025). */
export function PortalGate({ children }: { children: ReactNode }) {
  return (
    <ActAsGate kind="manufacturer">
      <PortalAccess>{children}</PortalAccess>
    </ActAsGate>
  )
}

function PortalAccess({ children }: { children: ReactNode }) {
  const { t } = useTranslation('manufacturer')
  const me = usePortalMe()
  if (me.isPending) return <LoadingState />
  if (me.isError && isApiError(me.error) && me.error.status === 403)
    return <EmptyState title={t('notManufacturer.title')} description={t('notManufacturer.help')} />
  return <>{children}</>
}
