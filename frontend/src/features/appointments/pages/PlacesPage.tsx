import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatNumber, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type AppointmentPlace,
  type AppointmentPurpose,
  PURPOSES,
  todayIso,
  usePlaceActions,
  usePlaces,
  useSlots,
} from '../api/appointmentApi'

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6]

function AddPlace() {
  const { t } = useTranslation('appointments')
  const apiError = useApiError()
  const { create } = usePlaceActions()
  const [nameBn, setNameBn] = useState('')
  const [nameEn, setNameEn] = useState('')
  const [address, setAddress] = useState('')
  const [purposes, setPurposes] = useState<AppointmentPurpose[]>([])
  return (
    <form
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        create.mutate(
          { name_bn: nameBn, name_en: nameEn, address_bn: address, purposes },
          {
            onSuccess: () => {
              toast.success(t('saved'))
              setNameBn('')
              setNameEn('')
              setAddress('')
              setPurposes([])
            },
            onError: (err) => toast.error(apiError(err)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('places.add')}</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t('places.nameBn')}
          value={nameBn}
          onChange={(e) => setNameBn(e.target.value)}
        />
        <TextField
          label={t('places.nameEn')}
          value={nameEn}
          onChange={(e) => setNameEn(e.target.value)}
        />
        <TextField
          label={t('places.address')}
          value={address}
          onChange={(e) => setAddress(e.target.value)}
        />
      </div>
      <fieldset className="m-0 flex flex-wrap gap-4 border-0 p-0">
        <legend className="text-sm">{t('places.purposes')}</legend>
        {PURPOSES.map((p) => (
          <label key={p} className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={purposes.includes(p)}
              onChange={(e) =>
                setPurposes((v) => (e.target.checked ? [...v, p] : v.filter((x) => x !== p)))
              }
            />
            {t(`purpose.${p}`)}
          </label>
        ))}
      </fieldset>
      <Button
        type="submit"
        className="min-h-11 justify-self-start"
        disabled={!nameBn || !nameEn || purposes.length === 0 || create.isPending}
      >
        {t('places.add')}
      </Button>
    </form>
  )
}

function Slots({ place }: { place: AppointmentPlace }) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const slots = useSlots({ place: place.id })
  const { bulk, close } = usePlaceActions()
  const [from, setFrom] = useState(todayIso)
  const [to, setTo] = useState(todayIso)
  const [days, setDays] = useState<number[]>([6, 0, 1, 2, 3])
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('11:00')
  const [capacity, setCapacity] = useState('1')
  const failed = (e: unknown) => toast.error(apiError(e))
  const clock = (v: string) => (lang === 'bn' ? toBnDigits(v.slice(0, 5)) : v.slice(0, 5))
  const input = (label: string, type: string, value: string, set: (v: string) => void) => (
    <Field label={label}>
      {(id) => (
        <Input
          id={id}
          type={type}
          className="min-h-11"
          value={value}
          onChange={(e) => set(e.target.value)}
        />
      )}
    </Field>
  )

  return (
    <section className="grid gap-3" aria-labelledby={`slots-${place.id}`}>
      <h3 id={`slots-${place.id}`} className="m-0 text-base font-semibold">
        {t('places.slots')}
      </h3>
      <form
        className="grid gap-3 rounded-xl border border-line bg-surface p-3"
        onSubmit={(e) => {
          e.preventDefault()
          bulk.mutate(
            {
              place: place.id,
              date_from: from,
              date_to: to,
              weekdays: days,
              times: [{ start, end }],
              capacity: Number(capacity),
            },
            {
              onSuccess: (r) =>
                toast.success(t('places.published', { n: formatNumber(r.created, lang) })),
              onError: failed,
            },
          )
        }}
      >
        <div className="grid gap-3 sm:grid-cols-5">
          {input(t('places.from'), 'date', from, setFrom)}
          {input(t('places.to'), 'date', to, setTo)}
          {input(t('places.start'), 'time', start, setStart)}
          {input(t('places.end'), 'time', end, setEnd)}
          {input(t('places.capacity'), 'number', capacity, setCapacity)}
        </div>
        <fieldset className="m-0 flex flex-wrap gap-3 border-0 p-0">
          <legend className="text-sm">{t('places.weekdays')}</legend>
          {WEEKDAYS.map((d) => (
            <label key={d} className="flex min-h-11 items-center gap-2">
              <input
                type="checkbox"
                checked={days.includes(d)}
                onChange={(e) =>
                  setDays((v) => (e.target.checked ? [...v, d] : v.filter((x) => x !== d)))
                }
              />
              {t(`weekday.${d}`)}
            </label>
          ))}
        </fieldset>
        <Button
          type="submit"
          className="min-h-11 justify-self-start"
          disabled={days.length === 0 || bulk.isPending}
        >
          {t('places.publish')}
        </Button>
      </form>
      {slots.data && slots.data.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('places.noSlots')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {(slots.data ?? []).map((s) => (
            <li
              key={s.id}
              className="flex flex-wrap items-center justify-between gap-2 border-t border-line py-1"
            >
              <span>
                {formatDate(s.date, lang)} · {clock(s.start_time)}–{clock(s.end_time)} ·{' '}
                {t('places.taken', {
                  booked: formatNumber(s.booked ?? 0, lang),
                  capacity: formatNumber(s.capacity ?? 0, lang),
                })}
              </span>
              {s.is_open ? (
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={close.isPending}
                  onClick={() => close.mutate(s.id, { onError: failed })}
                >
                  {t('places.close')}
                </Button>
              ) : (
                <span className="text-sm text-muted">{t('places.closed')}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** Appointment places (exam centres, offices) and their published time slots (X3.3). */
export default function PlacesPage() {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const q = usePlaces()
  const { toggle } = usePlaceActions()
  const [open, setOpen] = useState<string | null>(null)

  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />

  return (
    <div className="grid gap-4">
      <PageHeader title={t('places.title')} />
      <AddPlace />
      {(q.data ?? []).length === 0 ? (
        <EmptyState title={t('places.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {(q.data ?? []).map((p) => (
            <li key={p.id} className="grid gap-2 rounded-xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  <span className="font-semibold">{lang === 'bn' ? p.name_bn : p.name_en}</span>
                  <span className="block text-sm text-muted">
                    {p.purposes.map((x) => t(`purpose.${x}`)).join(', ')} ·{' '}
                    {p.is_active ? t('places.active') : t('places.inactive')}
                  </span>
                </span>
                <span className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    className="min-h-11"
                    aria-expanded={open === p.id}
                    onClick={() => setOpen(open === p.id ? null : p.id)}
                  >
                    {t('places.slots')}
                  </Button>
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() =>
                      toggle.mutate(
                        { id: p.id, is_active: !p.is_active },
                        { onError: (e) => toast.error(apiError(e)) },
                      )
                    }
                  >
                    {p.is_active ? t('places.retire') : t('places.restore')}
                  </Button>
                </span>
              </div>
              {open === p.id ? <Slots place={p} /> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
