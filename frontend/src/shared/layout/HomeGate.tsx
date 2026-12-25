import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate } from 'react-router'
import { OFFICER_MENU } from '@/apps/officer/menu'
import { useAccess } from '@/shared/auth/useAccess'
import { useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { ForbiddenPage } from '@/shared/pages/ErrorPages'
import { visibleGroups } from './menuFilter'

/** The officer home (X10.1): the dashboard is a permission of its own (`page.dashboard`). Without
 * it a user lands on their first allowed page — a committee member on the committee work (X3.4) —
 * and with no page at all on the 403 page. */
export function HomeGate({ children }: { children: ReactNode }) {
  const access = useAccess()
  const me = useMe()
  const { t } = useTranslation('common')
  // rights that could not be read are no rights: say so instead of drawing the dashboard
  if (!access.ready && access.isError) return <ErrorState message={t('state.error')} />
  if (!access.ready) return <LoadingState />
  // ADR-X85: the dashboard counts the whole city, so it is not a manufacturer's home
  const maker = me.data?.organisation?.kind === 'MANUFACTURER' && me.data?.is_super_admin !== true
  if (access.hasAny('page.dashboard') && !maker) return <>{children}</>
  if (access.hasAny('page.committee')) return <Navigate to="/committee" replace />
  const first = visibleGroups(
    OFFICER_MENU,
    access.has,
    me.data?.organisation?.kind,
    me.data?.is_super_admin === true,
  )
    .flatMap((g) => g.items)
    .find((i) => i.path !== '/')
  return first ? <Navigate to={first.path} replace /> : <ForbiddenPage />
}
