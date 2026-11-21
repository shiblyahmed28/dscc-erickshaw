import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { NidMeterData } from '../types'

const LEVEL: Record<NidMeterData['level'], { variant: ChipVariant; bar: string }> = {
  OK: { variant: 'neutral', bar: 'bg-muted' },
  AT_LIMIT: { variant: 'warning', bar: 'bg-warn' },
  OVER: { variant: 'critical', bar: 'bg-bad' },
}

/** Registrations against the per-NID limit: neutral below it, amber at it, red above it. The level
 * is also written as text, so colour is never the only signal. */
export function NidMeter({ meter }: { meter: NidMeterData }) {
  const { t } = useTranslation('profiles')
  const lang = useLang()
  const pct = Math.min(100, meter.limit > 0 ? (meter.count / meter.limit) * 100 : 0)
  const n = (v: number) => formatNumber(v, lang)
  return (
    <div className="grid gap-2" data-level={meter.level}>
      <div className="flex flex-wrap items-center gap-2">
        <strong
          className="text-2xl"
          aria-label={t('meter.label', { count: n(meter.count), limit: n(meter.limit) })}
        >
          {n(meter.count)}/{n(meter.limit)}
        </strong>
        <StatusChip variant={LEVEL[meter.level].variant}>
          {t(`meter.level.${meter.level}`)}
        </StatusChip>
      </div>
      <div
        className="h-2 overflow-hidden rounded-full bg-soft"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={meter.limit}
        aria-valuenow={meter.count}
        aria-label={t('meter.title')}
      >
        <div className={`h-full ${LEVEL[meter.level].bar}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
