import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { usePageGuard } from '@/shared/hooks/usePageGuard'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatClock } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayInDhaka } from '@/shared/i18n/today'
import { useBookingAction, useBookings, usePlaces, useSlots } from '../api/policeApi'
import type { Booking } from '../types'

type Filter = 'open' | 'REQUESTED' | 'CONFIRMED' | 'NO_SHOW' | 'CANCELLED' | 'all'

function Mover({
  booking,
  mode,
  onDone,
}: {
  booking: Booking
  mode: 'confirm' | 'reschedule'
  onDone: () => void
}) {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const act = useBookingAction()
  const places = usePlaces(booking.division)
  const slots = useSlots({ from: todayInDhaka() })
  const [slot, setSlot] = useState('')
  const [place, setPlace] = useState('')
  const [date, setDate] = useState(booking.proposed_dates[0] ?? '')
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('11:00')
  const [reason, setReason] = useState('')
  const free = (slots.data ?? []).filter(
    (s) => s.division === booking.division && s.is_open && s.free > 0,
  )
  const asked = booking.slot !== null && mode === 'confirm'
  const submit = () => {
    const body = slot ? { slot } : place ? { place, date, start_time: start, end_time: end } : {}
    act.mutate(
      { id: booking.id, action: mode, body: mode === 'reschedule' ? { ...body, reason } : body },
      {
        onSuccess: () => {
          toast.success(t('bookings.done'))
          onDone()
        },
        onError: (e) => toast.error(apiError(e)),
      },
    )
  }
  return (
    <div className="grid gap-2 rounded-lg border border-line bg-surface-2 p-3" data-testid="mover">
      {asked ? null : (
        <>
          <label className="grid gap-1 text-sm">
            {t('bookings.pickSlot')}
            <select
              className="min-h-11 rounded-md border border-input bg-transparent px-2"
              value={slot}
              onChange={(e) => setSlot(e.target.value)}
            >
              <option value="">{t('bookings.chooseSlot')}</option>
              {free.map((s) => (
                <option key={s.id} value={s.id}>
                  {formatDate(s.date, lang)} {formatClock(s.start_time, lang)}–
                  {formatClock(s.end_time, lang)} ·{' '}
                  {lang === 'bn' ? s.place_name_bn : s.place_name_en}
                </option>
              ))}
            </select>
          </label>
          {slot ? null : (
            <div className="grid gap-2 sm:grid-cols-4">
              <label className="grid gap-1 text-sm">
                {t('bookings.pickPlace')}
                <select
                  className="min-h-11 rounded-md border border-input bg-transparent px-2"
                  value={place}
                  onChange={(e) => setPlace(e.target.value)}
                >
                  <option value="">{t('slots.choosePlace')}</option>
                  {(places.data ?? []).map((p) => (
                    <option key={p.id} value={p.id}>
                      {lang === 'bn' ? p.name_bn : p.name_en}
                    </option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1 text-sm">
                {t('bookings.pickDate')}
                <Input
                  type="date"
                  className="min-h-11"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              </label>
              <label className="grid gap-1 text-sm">
                {t('bookings.start')}
                <Input
                  type="time"
                  className="min-h-11"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
              </label>
              <label className="grid gap-1 text-sm">
                {t('bookings.end')}
                <Input
                  type="time"
                  className="min-h-11"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </label>
            </div>
          )}
        </>
      )}
      {mode === 'reschedule' ? (
        <label className="grid gap-1 text-sm">
          {t('bookings.reasonOptional')}
          <Input className="min-h-11" value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      ) : null}
      <div className="flex gap-2">
        <Button className="min-h-11" onClick={submit} disabled={act.isPending}>
          {mode === 'confirm' ? t('bookings.confirm') : t('bookings.apply')}
        </Button>
        <Button variant="outline" className="min-h-11" onClick={onDone}>
          {t('bookings.close')}
        </Button>
      </div>
    </div>
  )
}

function Row({ b }: { b: Booking }) {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const act = useBookingAction()
  const [open, setOpen] = useState<null | 'confirm' | 'reschedule'>(null)
  const can = access.has('booking.manage')
  const run = (action: 'cancel' | 'no-show' | 'claim') =>
    act.mutate(
      { id: b.id, action },
      {
        onSuccess: () => toast.success(t('bookings.done')),
        onError: (e) => toast.error(apiError(e)),
      },
    )
  const isOpen = b.status === 'REQUESTED' || b.status === 'CONFIRMED'
  return (
    <li
      className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      data-testid="booking-row"
    >
      <div className="flex flex-wrap items-center gap-2">
        <strong>{b.application_no}</strong>
        <span className="text-sm">{b.applicant_name_bn}</span>
        <span className="rounded-full border border-line px-2 text-xs">
          {t(`status.${b.status}`)}
        </span>
        <span className="text-sm text-muted">
          {lang === 'bn' ? b.division_name_bn : b.division_name_en}
        </span>
        <span className="text-sm text-muted">
          {t('bookings.by')}:{' '}
          {(lang === 'bn' && b.assigned_to_name_bn) || b.assigned_to_name || t('bookings.queue')}
        </span>
      </div>
      <div className="text-sm">
        {b.scheduled_on ? (
          <span>
            {formatDate(b.scheduled_on, lang)} {formatClock(b.start_time, lang)}–
            {formatClock(b.end_time, lang)} · {lang === 'bn' ? b.place_name_bn : b.place_name_en}
          </span>
        ) : b.proposed_dates.length > 0 ? (
          <span>
            {t('bookings.proposed')}: {b.proposed_dates.map((d) => formatDate(d, lang)).join(', ')}
          </span>
        ) : null}
        {b.reschedule_count > 0 ? (
          <span className="ms-2 text-muted">{t('bookings.moved', { n: b.reschedule_count })}</span>
        ) : null}
      </div>
      {can && isOpen ? (
        <div className="flex flex-wrap gap-2">
          {b.assigned_to === null ? (
            <Button variant="outline" className="min-h-11" onClick={() => run('claim')}>
              {t('bookings.claim')}
            </Button>
          ) : null}
          {b.status === 'REQUESTED' ? (
            <Button className="min-h-11" onClick={() => setOpen('confirm')}>
              {t('bookings.confirm')}
            </Button>
          ) : null}
          <Button variant="outline" className="min-h-11" onClick={() => setOpen('reschedule')}>
            {t('bookings.reschedule')}
          </Button>
          {b.status === 'CONFIRMED' ? (
            <Button variant="outline" className="min-h-11" onClick={() => run('no-show')}>
              {t('bookings.noShow')}
            </Button>
          ) : null}
          <Button variant="outline" className="min-h-11" onClick={() => run('cancel')}>
            {t('bookings.cancel')}
          </Button>
        </div>
      ) : null}
      {open ? <Mover booking={b} mode={open} onDone={() => setOpen(null)} /> : null}
    </li>
  )
}

export default function BookingsPage() {
  const { t } = useTranslation('police')
  const apiError = useApiError()
  const [filter, setFilter] = useState<Filter>('open')
  const [mine, setMine] = useState(false)
  const [unassigned, setUnassigned] = useState(false)
  const status = filter === 'open' ? 'REQUESTED,CONFIRMED' : filter === 'all' ? undefined : filter
  const [page, setPage] = useState(1)
  const q = useBookings({ status, mine, unassigned, page })
  usePageGuard(q.error, page, setPage)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-3">
      <PageHeader title={t('bookings.title')} />
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label={t('bookings.title')}
          className="min-h-11 rounded-md border border-input bg-transparent px-2"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value as Filter)
            setPage(1)
          }}
        >
          {(['open', 'REQUESTED', 'CONFIRMED', 'NO_SHOW', 'CANCELLED', 'all'] as const).map((f) => (
            <option key={f} value={f}>
              {t(`bookings.filter.${f}`)}
            </option>
          ))}
        </select>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={mine}
            onChange={(e) => {
              setMine(e.target.checked)
              setPage(1)
            }}
          />
          {t('bookings.filter.mine')}
        </label>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={unassigned}
            onChange={(e) => {
              setUnassigned(e.target.checked)
              setPage(1)
            }}
          />
          {t('bookings.filter.unassigned')}
        </label>
      </div>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('bookings.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('bookings.title')}>
          {rows.map((b) => (
            <Row key={b.id} b={b} />
          ))}
        </ul>
      )}
      <Pager total={q.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}
