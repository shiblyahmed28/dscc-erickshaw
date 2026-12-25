import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { todayIso } from '@/features/appointments/api/appointmentApi'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatNumber, formatClock } from '@/shared/i18n/format'
import { useDemoDates } from '@/shared/auth/useDemoDates'
import { useLang } from '@/shared/i18n/useLang'
import { useBook, useCancelBooking, useCitizenBooking } from '../api/policeApi'

/** The citizen books the inspection time: a published slot, or up to three proposed dates. */
export function BookingPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCitizenBooking(applicationId)
  const book = useBook(applicationId)
  const cancel = useCancelBooking(applicationId)
  const demoDates = useDemoDates()
  const [dates, setDates] = useState(['', '', ''])
  const [note, setNote] = useState('')
  if (q.isLoading) return <LoadingState />
  const d = q.data
  if (!d) return null
  const b = d.booking
  const waiting = b && (b.status === 'REQUESTED' || b.status === 'CONFIRMED')
  const fail = (e: unknown) => toast.error(apiError(e))
  const proposed = dates.filter(Boolean)
  const canSlots = d.mode !== 'PROPOSE_ONLY'
  const canPropose = d.mode !== 'SLOTS_ONLY'
  return (
    <section
      aria-label={t('citizen.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      data-testid="booking-panel"
    >
      <h2 className="m-0 text-base font-semibold">{t('citizen.title')}</h2>
      {d.division ? (
        <p className="m-0 text-sm text-muted">
          {t('citizen.division', { name: lang === 'bn' ? d.division.name_bn : d.division.name_en })}
        </p>
      ) : (
        <p className="m-0 text-sm" role="alert">
          {t('citizen.unrouted')}
        </p>
      )}
      {d.reinspection_left !== null && d.reinspection_left !== undefined ? (
        <p className="m-0 text-sm" role="status" data-testid="reinspection-left">
          {d.reinspection_left > 0
            ? t('citizen.reinspectionLeft', { n: formatNumber(d.reinspection_left, lang) })
            : t('citizen.reinspectionNone')}
        </p>
      ) : null}
      {b ? (
        <div className="grid gap-1 text-sm" data-testid="booking-state">
          <strong>{t(`status.${b.status}`)}</strong>
          {b.status === 'CONFIRMED' && b.scheduled_on ? (
            <span>
              {t('citizen.confirmed', {
                date: formatDate(b.scheduled_on, lang),
                time: formatClock(b.start_time, lang),
                place: lang === 'bn' ? b.place_name_bn : b.place_name_en,
              })}
            </span>
          ) : null}
          {b.status === 'REQUESTED' ? <span>{t('citizen.waiting')}</span> : null}
          {b.status === 'REQUESTED' && b.scheduled_on ? (
            <span>
              {t('citizen.chosen', {
                date: formatDate(b.scheduled_on, lang),
                time: formatClock(b.start_time, lang),
                place: lang === 'bn' ? b.place_name_bn : b.place_name_en,
              })}
            </span>
          ) : null}
          {b.status === 'REQUESTED' && b.proposed_dates.length > 0 ? (
            <span>
              {t('citizen.proposedList', {
                dates: b.proposed_dates.map((x) => formatDate(x, lang)).join(', '),
              })}
            </span>
          ) : null}
          {b.status === 'NO_SHOW' ? <span>{t('citizen.noshow')}</span> : null}
        </div>
      ) : null}
      {waiting ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() =>
            cancel.mutate('', {
              onSuccess: () => toast.success(t('citizen.cancelled')),
              onError: fail,
            })
          }
        >
          {t('citizen.cancel')}
        </Button>
      ) : null}
      {d.can_book && d.division ? (
        <>
          {canSlots ? (
            <div className="grid gap-2">
              <h3 className="m-0 text-sm font-semibold">{t('citizen.slots')}</h3>
              {d.slots.length === 0 ? (
                <p className="m-0 text-sm text-muted">
                  {t('citizen.noSlots', { hint: canPropose ? t('citizen.noSlotsPropose') : '' })}
                </p>
              ) : (
                <ul className="m-0 grid list-none gap-2 p-0">
                  {d.slots.map((s) => (
                    <li key={s.id} className="flex flex-wrap items-center gap-2 text-sm">
                      <strong>{formatDate(s.date, lang)}</strong>
                      <span>
                        {formatClock(s.start_time, lang)}–{formatClock(s.end_time, lang)}
                      </span>
                      <span className="text-muted">
                        {lang === 'bn' ? s.place_name_bn : s.place_name_en}
                      </span>
                      <Button
                        className="min-h-11"
                        disabled={book.isPending}
                        onClick={() =>
                          book.mutate(
                            { slot: s.id },
                            { onSuccess: () => toast.success(t('citizen.booked')), onError: fail },
                          )
                        }
                      >
                        {t('citizen.pick')}
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
          {canPropose ? (
            <div className="grid gap-2">
              <h3 className="m-0 text-sm font-semibold">{t('citizen.propose')}</h3>
              <div className="grid gap-2 sm:grid-cols-3">
                {dates.map((v, i) => (
                  <label key={i} className="grid gap-1 text-sm">
                    {t('citizen.dateN', { n: formatNumber(i + 1, lang) })}
                    <Input
                      type="date"
                      min={demoDates ? undefined : todayIso()}
                      className="min-h-11"
                      value={v}
                      onChange={(e) =>
                        setDates(dates.map((x, j) => (j === i ? e.target.value : x)))
                      }
                    />
                  </label>
                ))}
              </div>
              <label className="grid gap-1 text-sm">
                {t('citizen.note')}
                <Input
                  className="min-h-11"
                  value={note}
                  maxLength={300}
                  onChange={(e) => setNote(e.target.value)}
                />
              </label>
              <Button
                className="min-h-11 justify-self-start"
                disabled={proposed.length === 0 || book.isPending}
                onClick={() =>
                  book.mutate(
                    { dates: proposed, note },
                    { onSuccess: () => toast.success(t('citizen.booked')), onError: fail },
                  )
                }
              >
                {t('citizen.send')}
              </Button>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  )
}
