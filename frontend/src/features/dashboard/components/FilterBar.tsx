import { RefreshCw } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useZones } from '@/features/geo/api/geoApi'
import { apiFetch } from '@/shared/api/client'
import { useAccess } from '@/shared/auth/useAccess'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import type { DashboardFilters, Period } from '../types'

const PERIODS: Period[] = ['today', '7d', '30d', 'month', 'fy', 'custom']

interface Props {
  filters: DashboardFilters
  onChange: (patch: Partial<DashboardFilters>) => void
  onReset: () => void
  onRefresh: () => void
  refreshing?: boolean
  isDefault: boolean
  /** On a zone dashboard the zone is fixed. */
  hideZones?: boolean
}

interface WardRow {
  id: string
  number: number
  name_bn: string
  name_en: string
  op_zone: string
}

/** Zone (multi, with swatches), ward (multi), period, capacity: all kept in the URL by the caller. */
export function FilterBar({
  filters,
  onChange,
  onReset,
  onRefresh,
  refreshing,
  isDefault,
  hideZones,
}: Props) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const access = useAccess()
  const zones = useZones()
  const wards = useQuery({
    queryKey: ['geo', 'wards', 'select'],
    queryFn: () => apiFetch<WardRow[]>('/geo/wards/'),
    retry: false,
    staleTime: 5 * 60_000,
  })
  const scoped = access.isAll('page.dashboard')
    ? null
    : new Set(access.scopesOf('page.dashboard').flatMap((s) => (s.type === 'OP_ZONE' ? s.ids : [])))
  const visibleZones = (zones.data ?? []).filter((z) => scoped === null || scoped.has(z.id))
  const zoneIds = filters.zones.length ? filters.zones : visibleZones.map((z) => z.id)
  const wardChoices = (wards.data ?? []).filter(
    (w) => !w.op_zone || zoneIds.length === 0 || zoneIds.includes(w.op_zone),
  )
  const toggle = (list: string[], id: string) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id]
  return (
    <section
      aria-label={t('filters.title')}
      className="print:hidden grid gap-3 rounded-xl border border-line bg-surface p-3"
    >
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t('filters.period')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={filters.period}
              onChange={(e) => onChange({ period: e.target.value as Period })}
            >
              {PERIODS.map((p) => (
                <option key={p} value={p}>
                  {t(`period.${p}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        {filters.period === 'custom' ? (
          <>
            <Field label={t('filters.from')}>
              {(id) => (
                <input
                  id={id}
                  type="date"
                  className={selectClass}
                  value={filters.from}
                  onChange={(e) => onChange({ from: e.target.value })}
                />
              )}
            </Field>
            <Field label={t('filters.to')}>
              {(id) => (
                <input
                  id={id}
                  type="date"
                  className={selectClass}
                  value={filters.to}
                  onChange={(e) => onChange({ to: e.target.value })}
                />
              )}
            </Field>
          </>
        ) : null}
        <Field label={t('filters.capacity')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={filters.capacity}
              onChange={(e) => onChange({ capacity: e.target.value as '' | '2' | '4' })}
            >
              <option value="">{t('filters.all')}</option>
              <option value="2">{formatNumber(2, lang)}</option>
              <option value="4">{formatNumber(4, lang)}</option>
            </select>
          )}
        </Field>
        <div className="ms-auto flex gap-2">
          <Button
            variant="outline"
            className="min-h-11"
            onClick={onRefresh}
            disabled={refreshing}
            aria-label={t('filters.refresh')}
          >
            <RefreshCw aria-hidden className={cn('size-4', refreshing && 'animate-spin')} />
            {t('filters.refresh')}
          </Button>
          <Button variant="outline" className="min-h-11" onClick={onReset} disabled={isDefault}>
            {t('filters.reset')}
          </Button>
        </div>
      </div>
      {hideZones ? null : (
        <div role="group" aria-label={t('filters.zones')} className="flex flex-wrap gap-2">
          {visibleZones.map((z) => {
            const on = filters.zones.includes(z.id)
            return (
              <button
                key={z.id}
                type="button"
                aria-pressed={on}
                onClick={() => onChange({ zones: toggle(filters.zones, z.id) })}
                className={cn(
                  'flex min-h-11 items-center gap-2 rounded-full border px-3 text-sm',
                  on ? 'border-brand bg-soft font-semibold' : 'border-line bg-surface',
                )}
              >
                <span
                  aria-hidden
                  className="size-3 rounded-full border border-line"
                  style={{ backgroundColor: z.colour_hex }}
                />
                {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
              </button>
            )
          })}
        </div>
      )}
      {wardChoices.length > 0 ? (
        <details className="text-sm">
          <summary className="min-h-11 cursor-pointer py-2">
            {t('filters.wards')}
            {filters.wards.length ? ` (${formatNumber(filters.wards.length, lang)})` : ''}
          </summary>
          <div className="mt-2 flex max-h-40 flex-wrap gap-2 overflow-auto">
            {wardChoices.map((w) => (
              <label
                key={w.id}
                className="flex min-h-11 items-center gap-1.5 rounded-lg border border-line px-2"
              >
                <input
                  type="checkbox"
                  checked={filters.wards.includes(w.id)}
                  onChange={() => onChange({ wards: toggle(filters.wards, w.id) })}
                />
                {formatNumber(w.number, lang)}
              </label>
            ))}
          </div>
        </details>
      ) : null}
    </section>
  )
}
