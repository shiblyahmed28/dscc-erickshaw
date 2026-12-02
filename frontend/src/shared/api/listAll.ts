import { apiFetch } from '@/shared/api/client'

interface Page<T> {
  results: T[]
  count: number
}

const PAGE_SIZE = 100 // the API's largest page
const MAX_PAGES = 20

/** Every row of a paginated list (for pickers and short lists that must not be cut off). */
export async function listAll<T>(path: string, params = new URLSearchParams()): Promise<T[]> {
  const out: T[] = []
  for (let page = 1; page <= MAX_PAGES; page += 1) {
    const p = new URLSearchParams(params)
    p.set('page_size', String(PAGE_SIZE))
    p.set('page', String(page))
    const r = await apiFetch<Page<T> | T[]>(`${path}?${p.toString()}`)
    if (Array.isArray(r)) return r
    out.push(...r.results)
    if (r.results.length < PAGE_SIZE || out.length >= r.count) break
  }
  return out
}
