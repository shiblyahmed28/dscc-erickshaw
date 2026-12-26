import { useTranslation } from 'react-i18next'
import { useWards, useZones } from '@/features/geo/api/geoApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { FixedReportFilters, ReportPeriod } from '../types'

const PERIODS: ReportPeriod[] = ['today', '7d', '30d', 'month', 'fy', 'custom']

/** X8.1: the ten module codes the backend's filter parser accepts. */
const MODULES = [
  'registration',
  'police_fitness',
  'enforcement',
  'manufacturer',
  'driving',
  'garage',
  'licensing',
  'ride',
  'finance',
  'reports',
  'administration',
]

type Props = {
  filters: FixedReportFilters
  onChange: (filters: FixedReportFilters) => void
  /** The report's own filters — a report that does not understand one does not show it. */
  available: string[]
  /** X8.1's review: the states the report's status filter may narrow to. When the report names
   * them, the status is a **list**; a free-text box made the officer guess the spelling, and a
   * wrong guess silently showed every row. */
  statusOptions?: string[]
}

/** X8.1: the common filters of the pre-built reports — the period, the area, the module and the
 * status. A filter the report does not understand is not offered. */
export function FixedReportFilterBar({ filters, onChange, available, statusOptions = [] }: Props) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const zones = useZones()
  const wards = useWards()
  const set = (patch: Partial<FixedReportFilters>) => onChange({ ...filters, ...patch })
  const shows = (name: string) => available.includes(name)

  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {shows('period') ? (
          <Field label={t('reports.period')}>
            {(id, describedBy) => (
              <select
                id={id}
                aria-describedby={describedBy}
                className={selectClass}
                value={filters.period}
                onChange={(event) => set({ period: event.target.value as ReportPeriod })}
              >
                {PERIODS.map((value) => (
                  <option key={value} value={value}>
                    {t(`reports.periodOptions.${value}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        {shows('from') && filters.period === 'custom' ? (
          <Field label={t('reports.from')}>
            {(id, describedBy) => (
              <input
                id={id}
                aria-describedby={describedBy}
                type="date"
                className={selectClass}
                value={filters.from}
                onChange={(event) => set({ from: event.target.value })}
              />
            )}
          </Field>
        ) : null}
        {shows('to') && filters.period === 'custom' ? (
          <Field label={t('reports.to')}>
            {(id, describedBy) => (
              <input
                id={id}
                aria-describedby={describedBy}
                type="date"
                className={selectClass}
                value={filters.to}
                onChange={(event) => set({ to: event.target.value })}
              />
            )}
          </Field>
        ) : null}
        {shows('op_zone') ? (
          <Field label={t('reports.zones')} hint={t('reports.noneMeansAll')}>
            {(id, describedBy) => (
              <select
                id={id}
                aria-describedby={describedBy}
                multiple
                size={4}
                className={`${selectClass} py-1`}
                value={filters.op_zone ? filters.op_zone.split(',') : []}
                onChange={(event) =>
                  set({
                    op_zone: Array.from(event.target.selectedOptions, (o) => o.value).join(','),
                  })
                }
              >
                {(zones.data ?? []).map((zone) => (
                  <option key={zone.id} value={zone.id}>
                    {lang === 'bn' ? zone.name_bn : zone.name_en} ({zone.code})
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        {shows('ward') ? (
          <Field label={t('reports.wards')} hint={t('reports.noneMeansAll')}>
            {(id, describedBy) => (
              <select
                id={id}
                aria-describedby={describedBy}
                multiple
                size={4}
                className={`${selectClass} py-1`}
                value={filters.ward ? filters.ward.split(',') : []}
                onChange={(event) =>
                  set({
                    ward: Array.from(event.target.selectedOptions, (o) => o.value).join(','),
                  })
                }
              >
                {(wards.data ?? []).map((ward) => (
                  <option key={ward.id} value={ward.id}>
                    {lang === 'bn' ? ward.name_bn : ward.name_en} ({formatNumber(ward.number, lang)}
                    )
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        {shows('module') ? (
          <Field label={t('reports.module')}>
            {(id, describedBy) => (
              <select
                id={id}
                aria-describedby={describedBy}
                className={selectClass}
                value={filters.module}
                onChange={(event) => set({ module: event.target.value })}
              >
                <option value="">{t('reports.all')}</option>
                {MODULES.map((code) => (
                  <option key={code} value={code}>
                    {t(`reports.moduleOptions.${code}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        {shows('status') ? (
          <Field label={t('reports.status')}>
            {(id, describedBy) =>
              statusOptions.length ? (
                <select
                  id={id}
                  aria-describedby={describedBy}
                  className={selectClass}
                  value={filters.status}
                  onChange={(event) => set({ status: event.target.value })}
                >
                  <option value="">{t('reports.all')}</option>
                  {statusOptions.map((state) => (
                    <option key={state} value={state}>
                      {t(`reports.statusOptions.${state}`, state)}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  id={id}
                  aria-describedby={describedBy}
                  className={selectClass}
                  placeholder={t('reports.statusPlaceholder')}
                  value={filters.status}
                  onChange={(event) => set({ status: event.target.value })}
                />
              )
            }
          </Field>
        ) : null}
        {shows('maker') ? (
          <TextField
            label={t('reports.maker')}
            value={filters.maker ?? ''}
            onChange={(event) => set({ maker: event.target.value })}
          />
        ) : null}
      </div>
    </section>
  )
}
