import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { EChart } from '@/shared/charts/EChart'
import { useThemeVersion } from '@/shared/charts/useThemeVersion'
import { barOption, horizontalBarOption, lineOption } from '@/shared/charts/options'
import { readChartTokens } from '@/shared/charts/tokens'
import { formatDate, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { Pipeline, RevenueSummary, Trend } from '../types'
import { ChartCard } from './ChartCard'

function useTokens() {
  const version = useThemeVersion()
  // re-read the CSS variables whenever the theme changes
  return useMemo(() => ({ ...readChartTokens() }), [version]) // eslint-disable-line react-hooks/exhaustive-deps
}

const num = (v: number | string) => Number(v)

/** Daily revenue (bars): the interim, invoice-based figure. */
export function RevenueChart({ trend }: { trend: Trend | undefined }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const tokens = useTokens()
  const pts = trend?.points ?? []
  const labels = pts.map((p) => formatDate(p.bucket, lang, 'numeric'))
  const values = pts.map((p) => num(p.value))
  const option = barOption(
    tokens,
    { value: (v) => formatMoney(v, lang, { compact: true }) },
    { labels, values },
  )
  const top = pts.reduce<{ bucket: string; v: number } | null>(
    (m, p) => (m === null || num(p.value) > m.v ? { bucket: p.bucket, v: num(p.value) } : m),
    null,
  )
  return (
    <ChartCard
      title={t('chart.revenue')}
      note={t('interim')}
      empty={pts.length === 0}
      summary={
        top
          ? t('chart.revenueSummary', {
              date: formatDate(top.bucket, lang),
              amount: formatMoney(top.v, lang),
            })
          : ''
      }
      chart={<EChart key={lang} option={option} label={t('chart.revenue')} />}
      table={{
        head: [t('charts.day'), t('charts.amount')],
        rows: pts.map((p) => [formatDate(p.bucket, lang), formatMoney(num(p.value), lang)]),
      }}
    />
  )
}

/** Collection by payment channel (horizontal bars). */
export function ChannelChart({ revenue }: { revenue: RevenueSummary | null }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const tokens = useTokens()
  const rows = Object.entries(revenue?.by_channel ?? {}).sort((a, b) => num(b[1]) - num(a[1]))
  const labels = rows.map(([c]) => t(`channel.${c}`, c))
  const values = rows.map(([, v]) => num(v))
  const option = horizontalBarOption(
    tokens,
    { value: (v) => formatMoney(v, lang, { compact: true }) },
    { labels, values },
  )
  return (
    <ChartCard
      title={t('chart.channel')}
      note={t('interim')}
      empty={rows.length === 0}
      summary={
        rows[0]
          ? t('chart.channelSummary', {
              channel: labels[0],
              amount: formatMoney(values[0] ?? 0, lang),
            })
          : ''
      }
      chart={<EChart key={lang} option={option} label={t('chart.channel')} />}
      table={{
        head: [t('charts.channel'), t('charts.amount')],
        rows: rows.map(([c, v]) => [t(`channel.${c}`, c), formatMoney(num(v), lang)]),
      }}
    />
  )
}

/** Application pipeline: how many applications reached each step, submitted to issued. */
export function PipelineChart({ pipeline }: { pipeline: Pipeline | undefined }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const tokens = useTokens()
  const stages = pipeline?.stages ?? []
  const data = stages.map((s) => ({ name: t(`stage.${s.stage}`), value: s.count }))
  const option = horizontalBarOption(
    tokens,
    { value: (v) => formatNumber(v, lang) },
    { labels: data.map((d) => d.name), values: data.map((d) => d.value) },
  )
  const first = stages[0]?.count ?? 0
  const last = stages[stages.length - 1]?.count ?? 0
  return (
    <ChartCard
      title={t('chart.pipeline')}
      empty={first === 0}
      summary={t('chart.pipelineSummary', {
        issued: formatNumber(last, lang),
        submitted: formatNumber(first, lang),
      })}
      chart={<EChart key={lang} option={option} label={t('chart.pipeline')} />}
      table={{
        head: [t('charts.stage'), t('charts.count')],
        rows: data.map((d) => [d.name, formatNumber(d.value, lang)]),
      }}
    />
  )
}

/** New registrations per day (line). */
export function RegistrationsChart({ trend }: { trend: Trend | undefined }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const tokens = useTokens()
  const pts = trend?.points ?? []
  const labels = pts.map((p) => formatDate(p.bucket, lang, 'numeric'))
  const values = pts.map((p) => num(p.value))
  const option = lineOption(tokens, { value: (v) => formatNumber(v, lang) }, { labels, values })
  const total = values.reduce((a, b) => a + b, 0)
  return (
    <ChartCard
      title={t('chart.registrations')}
      empty={pts.length === 0}
      summary={t('chart.registrationsSummary', { total: formatNumber(total, lang) })}
      chart={<EChart key={lang} option={option} label={t('chart.registrations')} />}
      table={{
        head: [t('charts.day'), t('charts.count')],
        rows: pts.map((p) => [formatDate(p.bucket, lang), formatNumber(num(p.value), lang)]),
      }}
    />
  )
}
