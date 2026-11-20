import type { ReactNode } from 'react'
import { useAccess } from './useAccess'

interface Props {
  /** One code, or several of which any one is enough. */
  perm: string | string[]
  children: ReactNode
  fallback?: ReactNode
}

/** Renders children only when the user holds the permission (UX only; the API enforces it). */
export function Can({ perm, children, fallback = null }: Props) {
  const access = useAccess()
  const codes = Array.isArray(perm) ? perm : [perm]
  return <>{access.hasAny(...codes) ? children : fallback}</>
}
