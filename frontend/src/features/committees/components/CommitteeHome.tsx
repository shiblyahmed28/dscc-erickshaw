import type { ReactNode } from 'react'
import { Navigate } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { LoadingState } from '@/shared/components/LoadingState'

/** A committee member sees nothing of the city's dashboard: their home is the committee work
 * (X3.4). Everyone with `page.dashboard` keeps the dashboard. */
export function CommitteeHome({ children }: { children: ReactNode }) {
  const access = useAccess()
  if (!access.ready && !access.isError) return <LoadingState />
  if (access.ready && !access.hasAny('page.dashboard') && access.hasAny('page.committee'))
    return <Navigate to="/committee" replace />
  return <>{children}</>
}
