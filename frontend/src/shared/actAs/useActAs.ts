import { useQueryClient } from '@tanstack/react-query'
import { useSyncExternalStore } from 'react'
import {
  getActAs,
  onActAsChange,
  setActAs,
  type ActAsChoice,
  type ActAsKind,
} from '@/shared/api/actAs'

/** The choice the super admin made for this tab (null when none). */
export function useActAs(kind: ActAsKind): ActAsChoice | null {
  const raw = useSyncExternalStore(
    onActAsChange,
    () => JSON.stringify(getActAs(kind)),
    () => 'null',
  )
  return JSON.parse(raw) as ActAsChoice | null
}

/** Choose (or, with null, stop) who to act as; every screen then reloads as that identity. */
export function useChoose(kind: ActAsKind) {
  const qc = useQueryClient()
  return (choice: ActAsChoice | null) => {
    setActAs(kind, choice)
    void qc.invalidateQueries()
  }
}
