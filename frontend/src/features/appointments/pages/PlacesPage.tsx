import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useWardOptions } from '@/features/geo/address/addressApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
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

/** Add a place, or change the one given. */
function PlaceForm({ place, onDone }: { place?: AppointmentPlace; onDone?: () => void }) {
  const { t } = useTranslation('appointments')
  const { t: tg } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const { create, update } = usePlaceActions()
  const wards = useWardOptions()
  const [nameBn, setNameBn] = useState(place?.name_bn ?? '')
  const [nameEn, setNameEn] = useState(place?.name_en ?? '')
  const [addressBn, setAddressBn] = useState(place?.address_bn ?? '')
  const [addressEn, setAddressEn] = useState(place?.address_en ?? '')
  const [ward, setWard] = useState(place?.ward ?? '')
  const [purposes, setPurposes] = useState<AppointmentPurpose[]>(place?.purposes ?? [])
  const title = place ? t('places.edit') : t('places.add')
  const callbacks = {
    onSuccess: () => {
      toast.success(t('saved'))
      if (!place) {
        setNameBn('')
        setNameEn('')
        setAddressBn('')
        setAddressEn('')
        setWard('')
        setPurposes([])
      }
      onDone?.()
    },
    onError: (err: unknown) => toast.error(apiError(err)),
  }
  return (
    <form
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      aria-label={title}
      onSubmit={(e) => {
        e.preventDefault()
        const body = {
          name_bn: nameBn,
          name_en: nameEn,
          address_bn: addressBn,
          address_en: addressEn,
          ward: ward || null,
          purposes,
        }
        if (place) update.mutate({ id: place.id, ...body }, callbacks)
        else create.mutate(body, callbacks)
      }}
    >
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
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
          label={t('places.addressBn')}
          value={addressBn}
          onChange={(e) => setAddressBn(e.target.value)}
        />
        <TextField
          label={t('places.addressEn')}
          value={addressEn}
          onChange={(e) => setAddressEn(e.target.value)}
        />
        <Field label={t('places.ward')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={ward}
              onChange={(e) => setWard(e.target.value)}
            >
              <option value="">{tg('address.noWard')}</option>
              {(wards.data ?? []).map((w) => (
                <option key={w.id} value={w.id}>
                  {tg('address.wardShort', { n: formatNumber(w.number, lang) })} ·{' '}
                  {lang === 'bn' ? w.name_bn : w.name_en}
                </option>
              ))}
            </select>
          )}
        </Field>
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
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          className="min-h-11"
          disabled={
            !nameBn || !nameEn || purposes.length === 0 || create.isPending || update.isPending
          }
        >
          {place ? t('save') : t('places.add')}
        </Button>
        {place ? (
          <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>
            {t('back')}
          </Button>
        ) : null}
      </div>
    </form>
  )
}

function Slots({ place }: { place: AppointmentPlace }) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const slots = useSlots({ place: place.id })
  const { bulk, close, reopen } = usePlaceActions()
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
                <span className="flex flex-wrap items-center gap-2">
                  <span className="text-sm text-muted">{t('places.closed')}</span>
                  <Button
                    variant="outline"
                    className="min-h-11"
                    disabled={reopen.isPending}
                    onClick={() => reopen.mutate(s.id, { onError: failed })}
                  >
                    {t('places.reopen')}
                  </Button>
                </span>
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
  const [editing, setEditing] = useState<string | null>(null)

  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />

  return (
    <div className="grid gap-4">
      <PageHeader title={t('places.title')} />
      <PlaceForm />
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
                  <Button
                    variant="outline"
                    className="min-h-11"
                    aria-expanded={editing === p.id}
                    onClick={() => setEditing(editing === p.id ? null : p.id)}
                  >
                    {t('places.edit')}
                  </Button>
                </span>
              </div>
              {editing === p.id ? <PlaceForm place={p} onDone={() => setEditing(null)} /> : null}
              {open === p.id ? <Slots place={p} /> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
