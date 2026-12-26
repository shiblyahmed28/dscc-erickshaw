import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useZones } from '@/features/geo/api/geoApi'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useTariffActions } from '../api/rideApi'
import { badFields, bodyOf, NUMBER_FIELDS, type TariffForm } from '../tariffForm'
import { Calculator } from './Calculator'

interface Props {
  /** The draft being changed; null makes a new version. */
  id: string | null
  title: string
  start: TariffForm
  onClose: () => void
}

/** The draft of a tariff version, with the calculator beside it. */
export function TariffEditor({ id, title, start, onClose }: Props) {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const zones = useZones()
  const { save } = useTariffActions()
  const [form, setForm] = useState(start)
  const [tried, setTried] = useState(false)
  const bad = badFields(form)
  const set = (patch: Partial<TariffForm>) => setForm((f) => ({ ...f, ...patch }))
  const errorOf = (field: string) =>
    tried && bad.includes(field) ? t('form.badNumber') : undefined

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <form
        aria-label={title}
        noValidate
        className="grid content-start gap-4 rounded-xl border border-line bg-surface p-4"
        onSubmit={(e) => {
          e.preventDefault()
          setTried(true)
          const body = bodyOf(form)
          if (body === null) return
          save.mutate(
            { id, body },
            {
              onSuccess: () => {
                toast.success(t('form.saved'))
                onClose()
              },
              onError: (error: unknown) => toast.error(apiError(error)),
            },
          )
        }}
      >
        <h2 className="m-0 text-lg font-semibold">{title}</h2>
        <TextField
          label={t('field.effective_from')}
          hint={t('form.startHelp')}
          type="datetime-local"
          value={form.effective_from}
          error={errorOf('effective_from')}
          onChange={(e) => set({ effective_from: e.target.value })}
        />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {NUMBER_FIELDS.map((name) => (
            <TextField
              key={name}
              label={t(`field.${name}`)}
              inputMode="decimal"
              value={form[name]}
              error={errorOf(name)}
              onChange={(e) => set({ [name]: e.target.value })}
            />
          ))}
          <Field label={t('field.rounding')}>
            {(fieldId) => (
              <select
                id={fieldId}
                className={selectClass}
                value={form.rounding}
                onChange={(e) => set({ rounding: e.target.value })}
              >
                {[1, 5, 10].map((n) => (
                  <option key={n} value={n}>
                    {t('form.roundTo', { n: formatNumber(n, lang) })}
                  </option>
                ))}
              </select>
            )}
          </Field>
        </div>
        <fieldset className="m-0 grid gap-3 rounded-lg border border-line p-3 sm:grid-cols-3">
          <legend className="px-1 font-semibold">{t('form.night')}</legend>
          <TextField
            label={t('field.night_start')}
            type="time"
            value={form.night_start}
            error={errorOf('night_start')}
            onChange={(e) => set({ night_start: e.target.value })}
          />
          <TextField
            label={t('field.night_end')}
            type="time"
            value={form.night_end}
            error={errorOf('night_end')}
            onChange={(e) => set({ night_end: e.target.value })}
          />
          <TextField
            label={t('field.night_multiplier')}
            inputMode="decimal"
            value={form.night_multiplier}
            error={errorOf('night_multiplier')}
            onChange={(e) => set({ night_multiplier: e.target.value })}
          />
        </fieldset>
        <fieldset className="m-0 grid gap-3 rounded-lg border border-line p-3 sm:grid-cols-2">
          <legend className="px-1 font-semibold">{t('form.zones')}</legend>
          <p className="m-0 text-[12.5px] text-muted sm:col-span-2">{t('form.zonesHelp')}</p>
          {(zones.data ?? []).map((z) => (
            <TextField
              key={z.code}
              label={pickLang({ ...z }, 'name', lang)}
              inputMode="decimal"
              value={form.zones[z.code] ?? ''}
              error={errorOf(`zone:${z.code}`)}
              onChange={(e) => set({ zones: { ...form.zones, [z.code]: e.target.value } })}
            />
          ))}
        </fieldset>
        <TextField
          label={t('field.note')}
          maxLength={300}
          value={form.note}
          onChange={(e) => set({ note: e.target.value })}
        />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" className="min-h-11" disabled={save.isPending}>
            {t('form.save')}
          </Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
            {t('form.cancel')}
          </Button>
        </div>
      </form>
      <Calculator tariff={bodyOf(form)} />
    </div>
  )
}
