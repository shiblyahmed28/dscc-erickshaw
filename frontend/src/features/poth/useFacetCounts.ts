import { keepPreviousData, useQueries } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export interface CountGroup {
  key: string
  values: string[]
}

/** How many rows each facet choice would give, with every other filter kept. Each count is one
 * request for a single row (the server's `count`), so the numbers are always the list's own. */
export function useFacetCounts(
  path: string,
  base: Record<string, string>,
  groups: CountGroup[],
  enabled = true,
): Record<string, number | undefined> {
  const asks = groups.flatMap((g) => g.values.map((v) => ({ key: g.key, value: v })))
  const results = useQueries({
    queries: asks.map((a) => {
      const params = new URLSearchParams()
      for (const [k, v] of Object.entries({ ...base, [a.key]: a.value })) {
        if (v.trim() !== '') params.set(k, v.trim())
      }
      params.set('page_size', '1')
      return {
        queryKey: ['facet-count', path, params.toString()],
        queryFn: () => apiFetch<{ count: number }>(`${path}?${params.toString()}`),
        enabled,
        staleTime: 30_000,
        placeholderData: keepPreviousData,
      }
    }),
  })
  const out: Record<string, number | undefined> = {}
  asks.forEach((a, i) => {
    out[`${a.key}:${a.value}`] = results[i]?.data?.count
  })
  return out
}
