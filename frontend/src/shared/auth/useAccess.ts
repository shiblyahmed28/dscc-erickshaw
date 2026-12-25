import { useMemo } from 'react'
import { useMe, type Me } from './useMe'

export interface Access {
  /** True once `/iam/me/` has answered (before that nothing is allowed, nothing is denied yet). */
  ready: boolean
  isError: boolean
  /** Why `/iam/me/` refused, for example an account of the other portal. */
  error?: unknown
  has: (code: string) => boolean
  hasAny: (...codes: string[]) => boolean
  scopesOf: (code: string) => NonNullable<Me['scopes'][string]>
  isAll: (code: string) => boolean
}

/**
 * What the signed-in user may do. Hiding things with this is UX only: the API enforces every
 * permission and scope (docs/RBAC.md §6).
 */
export function useAccess(): Access {
  const me = useMe()
  const data = me.data
  return useMemo(() => {
    const held = new Set(data?.permissions ?? [])
    const all = new Set(data?.all_scope_codes ?? [])
    return {
      ready: data !== undefined,
      isError: me.isError,
      error: me.error,
      has: (code) => held.has(code),
      hasAny: (...codes) => codes.some((c) => held.has(c)),
      scopesOf: (code) => data?.scopes[code] ?? [],
      isAll: (code) => all.has(code),
    }
  }, [data, me.isError, me.error])
}
