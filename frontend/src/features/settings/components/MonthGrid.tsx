import { useTranslation } from 'react-i18next'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { daysInMonth, isoDate, weekday } from '../lib/dates'
import type { CalendarException } from '../types'

interface Props {
  year: number
  month: number // 1-12
  weekendDays: number[] // JS weekday numbers are Sunday=0; the API sends Python's Monday=0
  exceptions: Map<string, CalendarException>
  today: string
  /** Past dates cannot be clicked unless the user is a super administrator. */
  canEditPast: boolean
  onPick: (iso: string) => void
}

/** Python weekday (Monday=0) of an ISO date, to compare with the API's weekend days. */
function pyWeekday(iso: string): number {
  return (weekday(iso) + 6) % 7
}

/** One month: weekends shaded, holidays and special working days marked, past days locked. */
export function MonthGrid({
  year,
  month,
  weekendDays,
  exceptions,
  today,
  canEditPast,
  onPick,
}: Props) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const first = isoDate(year, month, 1)
  const blanks = weekday(first)
  const cells = Array.from({ length: daysInMonth(year, month) }, (_, i) =>
    isoDate(year, month, i + 1),
  )
  const label = t(`calendar.months.${month - 1}`)

  return (
    <section
      aria-label={`${label} ${formatNumber(year, lang).replace(/,/g, '')}`}
      className="grid gap-1 rounded-xl border border-line bg-surface p-3"
    >
      <h4 className="m-0 text-sm font-semibold">{label}</h4>
      <div className="grid grid-cols-7 gap-1 text-center text-[11px] text-muted">
        {Array.from({ length: 7 }, (_, d) => (
          <span key={d}>{t(`calendar.weekdays.${d}`)}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {Array.from({ length: blanks }, (_, i) => (
          <span key={`b${i}`} />
        ))}
        {cells.map((iso) => {
          const weekend = weekendDays.includes(pyWeekday(iso))
          const exception = exceptions.get(iso)
          const holiday = exception ? !exception.is_working_day : false
          const special = exception ? exception.is_working_day : false
          const past = iso < today
          const locked = past && !canEditPast
          const state = holiday
            ? t('calendar.legend.holiday')
            : special
              ? t('calendar.legend.special')
              : weekend
                ? t('calendar.legend.weekend')
                : ''
          return (
            <button
              key={iso}
              type="button"
              data-date={iso}
              data-state={
                holiday ? 'holiday' : special ? 'special' : weekend ? 'weekend' : 'normal'
              }
              disabled={locked}
              aria-label={`${iso}${state ? `, ${state}` : ''}${locked ? `, ${t('calendar.legend.locked')}` : ''}`}
              title={
                exception ? (lang === 'bn' ? exception.note_bn : exception.note_en) || state : state
              }
              onClick={() => onPick(iso)}
              className={cn(
                'min-h-9 rounded-md text-[13px]',
                weekend && 'bg-soft text-muted',
                holiday && 'bg-bad text-white',
                special && 'bg-good text-white',
                iso === today && 'ring-2 ring-brand',
                locked ? 'cursor-not-allowed opacity-50' : 'hover:outline hover:outline-1',
              )}
            >
              {formatNumber(Number(iso.slice(8)), lang)}
            </button>
          )
        })}
      </div>
    </section>
  )
}
