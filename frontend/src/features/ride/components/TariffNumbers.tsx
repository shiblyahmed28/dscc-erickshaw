import { useTranslation } from 'react-i18next'
import { formatClock, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { Tariff } from '../api/rideApi'

const MONEY = [
  'base_fare',
  'per_km',
  'min_fare',
  'booking_fee',
  'prebook_fee',
  'per_wait_min',
  'cancel_fee_after_arrival',
] as const
const TIME = ['night_start', 'night_end'] as const

/** Every number of a version, for the person who approves it. */
export function TariffNumbers({ tariff }: { tariff: Tariff }) {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const zones = Object.entries(tariff.zone_multiplier as Record<string, string>)
  const rows: [string, string][] = [
    ...MONEY.map((k): [string, string] => [t(`field.${k}`), formatMoney(tariff[k], lang)]),
    [t('field.base_km'), formatNumber(tariff.base_km, lang, { decimals: 2 })],
    [t('field.free_wait_min'), formatNumber(tariff.free_wait_min, lang)],
    [t('field.night_multiplier'), formatNumber(tariff.night_multiplier, lang, { decimals: 2 })],
    ...TIME.map((k): [string, string] => [t(`field.${k}`), formatClock(tariff[k], lang)]),
    [t('field.rounding'), t('form.roundTo', { n: formatNumber(tariff.rounding, lang) })],
    ...zones.map(([code, by]): [string, string] => [
      `${t('calc.zone')} ${code}`,
      formatNumber(by, lang, { decimals: 2 }),
    ]),
  ]
  return (
    <dl className="m-0 grid max-h-72 grid-cols-[1fr_auto] gap-x-4 gap-y-1 overflow-y-auto text-sm">
      {rows.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="text-muted-foreground">{name}</dt>
          <dd className="m-0 text-end font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
