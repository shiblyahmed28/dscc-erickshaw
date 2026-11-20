import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { useMe } from '@/shared/auth/useMe'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useCalendar, useWorkingDaysMutation } from '../api/settingsApi'
import { DayDialog } from '../components/DayDialog'
import { ImportDialog } from '../components/ImportDialog'
import { MonthGrid } from '../components/MonthGrid'
import { todayDhaka, weekday } from '../lib/dates'

function Legend() {
  const { t } = useTranslation('settings')
  const items: Array<[string, string]> = [
    ['bg-soft', 'weekend'],
    ['bg-bad', 'holiday'],
    ['bg-good', 'special'],
    ['ring-2 ring-brand bg-surface', 'today'],
  ]
  return (
    <ul className="m-0 flex list-none flex-wrap gap-4 p-0 text-sm">
      {items.map(([cls, key]) => (
        <li key={key} className="flex items-center gap-2">
          <span aria-hidden className={`inline-block size-4 rounded ${cls}`} />
          {t(`calendar.legend.${key}`)}
        </li>
      ))}
      <li className="text-muted">{t('calendar.legend.locked')}</li>
    </ul>
  )
}

function WorkingDaysHelper() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const calc = useWorkingDaysMutation()
  const [start, setStart] = useState(todayDhaka())
  const [n, setN] = useState('30')
  return (
    <section
      aria-label={t('calendar.helper.title')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-base font-semibold">{t('calendar.helper.title')}</h3>
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        <TextField
          label={t('calendar.helper.start')}
          type="date"
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
        <TextField
          label={t('calendar.helper.days')}
          type="number"
          min={0}
          max={3650}
          value={n}
          onChange={(e) => setN(e.target.value)}
        />
        <Button
          disabled={!start || n === '' || calc.isPending}
          onClick={() => calc.mutate({ from: start, n: Number(n) })}
        >
          {t('calendar.helper.calculate')}
        </Button>
      </div>
      {calc.data ? (
        <p role="status" className="m-0 font-semibold">
          {t('calendar.helper.result', {
            n: formatNumber(calc.data.n, lang),
            start: formatDate(calc.data.from, lang),
            result: formatDate(calc.data.result, lang),
          })}
        </p>
      ) : null}
    </section>
  )
}

export default function CalendarPage() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const me = useMe()
  const access = useAccess()
  const today = todayDhaka()
  const [year, setYear] = useState(Number(today.slice(0, 4)))
  const [picked, setPicked] = useState<string | null>(null)
  const [importing, setImporting] = useState(false)
  const calendar = useCalendar(year)
  const isSuper = me.data?.is_super_admin === true
  const exceptions = useMemo(
    () => new Map((calendar.data?.exceptions ?? []).map((e) => [e.date, e])),
    [calendar.data],
  )
  const weekend = calendar.data?.weekend_days ?? [4, 5]
  const years = Array.from({ length: 7 }, (_, i) => Number(today.slice(0, 4)) - 3 + i)
  // Python weekday (Monday = 0) → is the picked day a default working day?
  const defaultWorking = (iso: string) => !weekend.includes((weekday(iso) + 6) % 7)

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('calendar.title')}
        subtitle={t('calendar.subtitle')}
        actions={
          <Can perm="settings.rules_manage">
            <Button variant="outline" onClick={() => setImporting(true)}>
              {t('calendar.import.open')}
            </Button>
          </Can>
        }
      />
      <div className="flex flex-wrap items-end gap-4">
        <Field label={t('calendar.year')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
            >
              {years.map((y) => (
                <option key={y} value={y}>
                  {formatNumber(y, lang).replace(/,/g, '')}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Legend />
      </div>
      {calendar.isLoading ? <LoadingState /> : null}
      {calendar.isError ? (
        <ErrorState message={apiError(calendar.error)} onRetry={() => void calendar.refetch()} />
      ) : null}
      {calendar.data ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 12 }, (_, i) => (
            <MonthGrid
              key={i}
              year={year}
              month={i + 1}
              weekendDays={weekend}
              exceptions={exceptions}
              today={today}
              canEditPast={isSuper}
              onPick={setPicked}
            />
          ))}
        </div>
      ) : null}
      <WorkingDaysHelper />
      <DayDialog
        day={picked}
        exception={picked ? exceptions.get(picked) : undefined}
        defaultWorking={picked ? defaultWorking(picked) : true}
        today={today}
        isSuperAdmin={isSuper}
        canWrite={access.has('settings.rules_manage')}
        onClose={() => setPicked(null)}
      />
      <ImportDialog open={importing} onClose={() => setImporting(false)} />
    </div>
  )
}
