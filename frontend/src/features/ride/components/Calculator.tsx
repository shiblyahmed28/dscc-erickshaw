import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useZones } from '@/features/geo/api/geoApi'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { useDebouncedValue } from '@/shared/hooks/useDebouncedValue'
import { formatMoney, formatNumber, pickLang, toAsciiDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type Calculation,
  type CalculatorInput,
  type TariffInput,
  useCalculation,
  useRidePlaces,
} from '../api/rideApi'
import { dhakaField, dhakaMoment } from '../tariffForm'

function Breakdown({ result }: { result: Calculation }) {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const b = result.breakdown
  const money = (value: string) => formatMoney(value, lang)
  const rows: [string, string][] = [
    [t('calc.base'), money(b.base_fare)],
    [t('calc.distanceFare'), money(b.distance_fare)],
  ]
  if (b.min_fare_applied) rows.push([t('calc.minApplied'), ''])
  if (b.night) rows.push([t('calc.night'), `× ${formatNumber(Number(b.night_multiplier), lang)}`])
  if (Number(b.zone_multiplier) !== 1)
    rows.push([t('calc.zone'), `× ${formatNumber(Number(b.zone_multiplier), lang)}`])
  if (Number(b.booking_fee) > 0) rows.push([t('field.booking_fee'), money(b.booking_fee)])
  if (Number(b.prebook_fee) > 0) rows.push([t('field.prebook_fee'), money(b.prebook_fee)])
  if (Number(b.rounding_added) > 0) rows.push([t('calc.rounding'), money(b.rounding_added)])
  return (
    <div role="status" className="grid gap-2 rounded-lg bg-soft p-3">
      <p className="m-0 text-2xl font-bold" data-testid="ride-calc-fare">
        {money(result.fare)}
      </p>
      <p className="m-0 text-sm text-muted">
        {t('calc.distance', { km: formatNumber(result.distance_m / 1000, lang) })}
        {result.duration_s !== null
          ? ` · ${t('calc.minutes', { n: formatNumber(Math.ceil(result.duration_s / 60), lang) })}`
          : ''}
        {result.approximate ? ` · ${t('calc.approximate')}` : ''}
      </p>
      <dl className="m-0 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt>{label}</dt>
            <dd className="m-0 text-right tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/** Try the numbers of the form: type a distance, or pick two landmarks. Nothing is saved. */
export function Calculator({ tariff }: { tariff: TariffInput | null }) {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const places = useRidePlaces()
  const zones = useZones()
  const [mode, setMode] = useState<'km' | 'places'>('km')
  const [km, setKm] = useState('3')
  const [zone, setZone] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [at, setAt] = useState(() => dhakaField(new Date()))
  const [prebook, setPrebook] = useState(false)

  const list = (places.data ?? []).filter((p) => p.is_active)
  const a = list.find((p) => p.id === from)
  const b = list.find((p) => p.id === to)
  const distance = toAsciiDigits(km).trim()
  const common = tariff && at ? { tariff, at: dhakaMoment(at), prebook } : null
  let body: CalculatorInput | null = null
  if (common && mode === 'km' && /^\d+(\.\d{1,2})?$/.test(distance) && Number(distance) > 0)
    body = { ...common, km: distance, zone_code: zone }
  if (common && mode === 'places' && a && b)
    body = {
      ...common,
      pickup: { lat: a.lat, lng: a.lng },
      drop: { lat: b.lat, lng: b.lng },
      zone_code: '',
    }
  const settled = useDebouncedValue(body ? JSON.stringify(body) : '', 300)
  const result = useCalculation(settled ? (JSON.parse(settled) as CalculatorInput) : null)

  const placePicker = (label: string, value: string, set: (id: string) => void) => (
    <Field label={label}>
      {(id) => (
        <select id={id} className={selectClass} value={value} onChange={(e) => set(e.target.value)}>
          <option value="">{t('calc.choose')}</option>
          {list.map((p) => (
            <option key={p.id} value={p.id}>
              {pickLang({ ...p }, 'name', lang)}
            </option>
          ))}
        </select>
      )}
    </Field>
  )

  return (
    <section
      aria-label={t('calc.title')}
      className="grid content-start gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-base font-semibold">{t('calc.title')}</h3>
      <div className="flex flex-wrap gap-2" role="group" aria-label={t('calc.by')}>
        {(['km', 'places'] as const).map((m) => (
          <Button
            key={m}
            type="button"
            variant={mode === m ? 'default' : 'outline'}
            aria-pressed={mode === m}
            className="min-h-11"
            onClick={() => setMode(m)}
          >
            {t(`calc.mode.${m}`)}
          </Button>
        ))}
      </div>
      {mode === 'km' ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('calc.km')}
            inputMode="decimal"
            value={km}
            onChange={(e) => setKm(e.target.value)}
          />
          <Field label={t('calc.zonePick')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={zone}
                onChange={(e) => setZone(e.target.value)}
              >
                <option value="">{t('calc.anyZone')}</option>
                {(zones.data ?? []).map((z) => (
                  <option key={z.code} value={z.code}>
                    {pickLang({ ...z }, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {placePicker(t('calc.from'), from, setFrom)}
          {placePicker(t('calc.to'), to, setTo)}
        </div>
      )}
      <TextField
        label={t('calc.at')}
        type="datetime-local"
        value={at}
        onChange={(e) => setAt(e.target.value)}
      />
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input
          type="checkbox"
          className="size-5"
          checked={prebook}
          onChange={(e) => setPrebook(e.target.checked)}
        />
        {t('calc.prebook')}
      </label>
      {body === null ? (
        <p className="m-0 text-sm text-muted">
          {t(tariff === null ? 'calc.fillForm' : 'calc.fillTrip')}
        </p>
      ) : result.isError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {apiError(result.error)}
        </p>
      ) : result.data ? (
        <Breakdown result={result.data} />
      ) : null}
    </section>
  )
}
