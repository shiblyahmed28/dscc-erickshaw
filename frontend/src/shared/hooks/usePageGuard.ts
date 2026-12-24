import { useEffect } from 'react'
import { ApiError } from '@/shared/api/errors'

/** A page that no longer exists (its last row was just decided, or a filter shrank the list) is
 * answered with 404. Step back to the page before it instead of showing an error. */
export function usePageGuard(error: unknown, page: number, setPage: (page: number) => void) {
  const gone = error instanceof ApiError && error.status === 404 && page > 1
  useEffect(() => {
    if (gone) setPage(page - 1)
  }, [gone, page, setPage])
}
