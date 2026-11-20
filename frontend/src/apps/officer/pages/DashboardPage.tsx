import { useTranslation } from 'react-i18next'
import { KpiTile } from '@/shared/components/KpiTile'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

// Sample values only (P5.2 builds the real dashboard); they mirror the approved mockup.
const SAMPLE = { registered: 12847, eligible: 12076, operating: 7312, revenue: 33_600_000 }

export default function DashboardPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const tag = t('sample')
  return (
    <div className="grid gap-4">
      <PageHeader title={t('portal.officer')} subtitle={t('dashboard.subtitle')} />
      <div className="grid grid-cols-[repeat(auto-fit,minmax(148px,1fr))] gap-3">
        <KpiTile
          hero
          tag={tag}
          label={t('dashboard.kpi.registered')}
          value={formatNumber(SAMPLE.registered, lang)}
        />
        <KpiTile
          tag={tag}
          label={t('dashboard.kpi.eligible')}
          value={formatNumber(SAMPLE.eligible, lang)}
        />
        <KpiTile
          tag={tag}
          label={t('dashboard.kpi.operating')}
          value={formatNumber(SAMPLE.operating, lang)}
        />
        <KpiTile
          tag={tag}
          label={t('dashboard.kpi.revenue')}
          value={formatMoney(SAMPLE.revenue, lang, { compact: true })}
        />
      </div>
      <p className="m-0 text-[12.5px] text-muted">{t('dashboard.sampleNote')}</p>
    </div>
  )
}
