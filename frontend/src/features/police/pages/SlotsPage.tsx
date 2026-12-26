import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatNumber, formatClock } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayInDhaka } from '@/shared/i18n/today'
import { useCloseSlot, usePlaces, usePublishSlots, useSlots } from '../api/policeApi'

export default function SlotsPage() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const places = usePlaces()
  const [place, setPlace] = useState('')
  const [dates, setDates] = useState('')
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('13:00')
  const [capacity, setCapacity] = useState(5)
  const slots = useSlots({ from: todayInDhaka() })
  const publish = usePublishSlots()
  const close = useCloseSlot()
  const list = (dates.match(/\d{4}-\d{2}-\d{2}/g) ?? []) as string[]
  // said beside the form, in words, before the server is asked (B-145)
  const problem =
    end <= start
      ? 'slots.endFirst'
      : !(capacity >= 1 && capacity <= 200)
        ? 'slots.capacityWrong'
        : ''
  const told = (made: number) => {
    const asked = new Set(list).size
    if (made > 0) toast.success(t('slots.published', { n: formatNumber(made, lang) }))
    if (made < asked) toast.info(t('slots.already', { n: formatNumber(asked - made, lang) }))
  }
  return (
    <div className="grid gap-4">
      <PageHeader title={t('slots.title')} />
      <section
        aria-label={t('slots.publish')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-3"
      >
        <h2 className="m-0 text-base font-semibold">{t('slots.publish')}</h2>
        <label className="grid gap-1 text-sm">
          {t('slots.place')}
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
          {t('slots.dates')}
          <textarea
            className="min-h-24 rounded-md border border-input bg-transparent p-2"
            dir="ltr"
            value={dates}
            onChange={(e) => setDates(e.target.value)}
          />
        </label>
        <div className="grid gap-2 sm:grid-cols-3">
          <label className="grid gap-1 text-sm">
            {t('slots.start')}
            <Input
              type="time"
              className="min-h-11"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t('slots.end')}
            <Input
              type="time"
              className="min-h-11"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t('slots.capacity')}
            <Input
              type="number"
              min={1}
              className="min-h-11"
              value={capacity}
              onChange={(e) => setCapacity(Number(e.target.value))}
            />
          </label>
        </div>
        {problem ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {t(problem)}
          </p>
        ) : null}
        <Button
          className="min-h-11 justify-self-start"
          disabled={!place || list.length === 0 || problem !== '' || publish.isPending}
          onClick={() =>
            publish.mutate(
              { place, dates: list, start_time: start, end_time: end, capacity },
              {
                onSuccess: (made) => told(made.length),
                onError: (e) => toast.error(apiError(e)),
              },
            )
          }
        >
          {t('slots.submit')}
        </Button>
      </section>
      {slots.isLoading ? (
        <LoadingState />
      ) : (slots.data ?? []).length === 0 ? (
        <EmptyState title={t('slots.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('slots.title')}>
          {(slots.data ?? []).map((s) => (
            <li
              key={s.id}
              className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-3"
            >
              <strong>{formatDate(s.date, lang)}</strong>
              <span className="text-sm">
                {formatClock(s.start_time, lang)}–{formatClock(s.end_time, lang)}
              </span>
              <span className="text-sm text-muted">
                {lang === 'bn' ? s.place_name_bn : s.place_name_en}
              </span>
              <span className="text-sm">
                {t('slots.free', {
                  free: formatNumber(s.free, lang),
                  capacity: formatNumber(s.capacity, lang),
                })}
              </span>
              {s.is_open ? (
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => close.mutate(s.id, { onError: (e) => toast.error(apiError(e)) })}
                >
                  {t('slots.closeSlot')}
                </Button>
              ) : (
                <span className="text-sm text-muted">{t('slots.closed')}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
