import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router'
import { DEFAULT_FILTERS, type DashboardFilters, type Period } from '../types'

const PERIODS: Period[] = ['today', '7d', '30d', 'month', 'fy', 'custom']

/** Parse the dashboard filters from a query string. */
export function parseFilters(params: URLSearchParams): DashboardFilters {
  const period = params.get('period') as Period | null
  const capacity = params.get('capacity')
  const list = (key: string) =>
    (params.get(key) ?? '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
  return {
    zones: list('zone'),
    wards: list('ward'),
    capacity: capacity === '2' || capacity === '4' ? capacity : '',
    period: period && PERIODS.includes(period) ? period : 'today',
    from: params.get('from') ?? '',
    to: params.get('to') ?? '',
  }
}

/** The query string the filters stand for (defaults are left out so URLs stay short). */
export function filtersToParams(f: DashboardFilters): URLSearchParams {
  const p = new URLSearchParams()
  if (f.zones.length) p.set('zone', f.zones.join(','))
  if (f.wards.length) p.set('ward', f.wards.join(','))
  if (f.capacity) p.set('capacity', f.capacity)
  if (f.period !== 'today') p.set('period', f.period)
  if (f.period === 'custom') {
    if (f.from) p.set('from', f.from)
    if (f.to) p.set('to', f.to)
  }
  return p
}

/** The same filters in the names the reports API uses. */
export function apiQuery(f: DashboardFilters): string {
  const p = new URLSearchParams()
  if (f.zones.length) p.set('op_zone', f.zones.join(','))
  if (f.wards.length) p.set('ward', f.wards.join(','))
  if (f.capacity) p.set('capacity', f.capacity)
  p.set('period', f.period)
  if (f.period === 'custom') {
    if (f.from) p.set('from', f.from)
    if (f.to) p.set('to', f.to)
  }
  return p.toString()
}

/** Dashboard filters kept in the URL: views are shareable and survive a reload. */
export function useDashboardFilters(pinnedZone?: string) {
  const [params, setParams] = useSearchParams()
  const filters = useMemo(() => {
    const f = parseFilters(params)
    return pinnedZone ? { ...f, zones: [pinnedZone] } : f
  }, [params, pinnedZone])
  const set = useCallback(
    (patch: Partial<DashboardFilters>) => {
      const next = { ...parseFilters(params), ...patch }
      setParams(filtersToParams(next), { replace: true })
    },
    [params, setParams],
  )
  const reset = useCallback(() => setParams(new URLSearchParams(), { replace: true }), [setParams])
  const isDefault = filtersToParams(filters).toString() === ''
  return { filters: filters ?? DEFAULT_FILTERS, set, reset, isDefault, query: apiQuery(filters) }
}
