import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useDemoDates } from '@/shared/auth/useDemoDates'
import { Field, selectClass } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate, formatNumber, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type AppointmentPurpose, type TimeBody, todayIso, useSlots } from '../api/appointmentApi'

interface Props {
  purpose: AppointmentPurpose
  busy: boolean
  submitLabel: string
  onSubmit: (time: TimeBody) => void
  onCancel: () => void
  /** A move may change only the officers: choosing no new time then keeps the old one. */
  allowKeep?: boolean
}

/** When an appointment is: a published slot, or (visits only) a date of the officer's own. */
export function TimeForm({ purpose, busy, submitLabel, onSubmit, onCancel, allowKeep }: Props) {
  const { t } = useTranslation('appointments')
  const demoDates = useDemoDates()
  const lang = useLang()
  const exam = purpose === 'DL_EXAM'
  const [useDate, setUseDate] = useState(false)
  const [slot, setSlot] = useState('')
  const [date, setDate] = useState('')
  const [start, setStart] = useState('')
  const [location, setLocation] = useState('')
  const slots = useSlots({ purpose, open: true }, !useDate)
  const clock = (v: string) => (lang === 'bn' ? toBnDigits(v.slice(0, 5)) : v.slice(0, 5))
  const chosen = useDate ? Boolean(date) : Boolean(slot)
  const ready = chosen || Boolean(allowKeep)

  return (
    <form
      className="grid gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (!ready) return
        if (!chosen) onSubmit({})
        else onSubmit(useDate ? { date, start_time: start || null, location } : { slot })
      }}
    >
      {!exam ? (
        <fieldset className="m-0 flex flex-wrap gap-4 border-0 p-0">
          <legend className="sr-only">{t('field.slot')}</legend>
          <label className="flex min-h-11 items-center gap-2">
            <input type="radio" checked={!useDate} onChange={() => setUseDate(false)} />
            {t('useSlot')}
          </label>
          <label className="flex min-h-11 items-center gap-2">
            <input type="radio" checked={useDate} onChange={() => setUseDate(true)} />
            {t('useDate')}
          </label>
        </fieldset>
      ) : null}
      {useDate ? (
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t('field.date')}>
            {(id) => (
              <Input
                id={id}
                type="date"
                min={demoDates ? undefined : todayIso()}
                className="min-h-11"
                value={date}
                onChange={(e) => setDate(e.target.value)}
              />
            )}
          </Field>
          <Field label={t('field.start')}>
            {(id) => (
              <Input
                id={id}
                type="time"
                className="min-h-11"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            )}
          </Field>
          <Field label={t('field.location')} hint={t('locationHint')}>
            {(id, describedBy) => (
              <Input
                id={id}
                aria-describedby={describedBy}
                className="min-h-11"
                value={location}
                maxLength={255}
                onChange={(e) => setLocation(e.target.value)}
              />
            )}
          </Field>
        </div>
      ) : (
        <Field
          label={t('field.slot')}
          hint={slots.data && slots.data.length === 0 ? t('noSlots') : undefined}
        >
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={slot}
              onChange={(e) => setSlot(e.target.value)}
            >
              <option value="">{t('pick')}</option>
              {(slots.data ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {t('slotLabel', {
                    date: formatDate(s.date, lang),
                    time: clock(s.start_time),
                    place: lang === 'bn' ? s.place_name_bn : s.place_name_en,
                    free: formatNumber((s.capacity ?? 0) - (s.booked ?? 0), lang),
                  })}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" className="min-h-11" disabled={!ready || busy}>
          {submitLabel}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onCancel}>
          {t('back')}
        </Button>
      </div>
    </form>
  )
}
