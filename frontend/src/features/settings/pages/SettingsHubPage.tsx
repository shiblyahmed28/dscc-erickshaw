import type { LucideIcon } from 'lucide-react'
import {
  Bell,
  Bike,
  Boxes,
  Building2,
  CalendarDays,
  Gavel,
  Hash,
  MapPinned,
  Percent,
  Scale,
  PenLine,
  ShieldAlert,
  Wallet,
  Workflow,
} from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { Can } from '@/shared/auth/Can'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useManufacturers, useModels } from '@/features/vehicles/api/vehicleApi'
import { useCalendar, useFees, useRules, useSettingsOverview } from '../api/settingsApi'
import type { SettingOwner } from '../api/settingsApi'
import { NidLimitCard } from '../components/NidLimitCard'
import { RegistrySettings } from '../components/RegistrySettings'
import { todayDhaka } from '../lib/dates'

interface CardProps {
  to: string
  icon: LucideIcon
  title: string
  summary: string
}

function HubCard({ to, icon: Icon, title, summary }: CardProps) {
  const { t } = useTranslation('settings')
  return (
    <Link
      to={to}
      className="grid min-h-28 content-start gap-1 rounded-xl border border-line bg-surface p-4 text-inherit no-underline hover:bg-soft"
    >
      <Icon aria-hidden className="size-6 text-brand" />
      <span className="text-base font-semibold">{title}</span>
      <span className="text-sm text-muted">{summary}</span>
      <span className="text-[12.5px] text-brand">{t('hub.open')}</span>
    </Link>
  )
}

/** The DSCC cards: regulated values, fees, the calendar, geography, offices and the pages of the structured settings. */
function DsccCards() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const rules = useRules()
  const fees = useFees()
  const year = Number(todayDhaka().slice(0, 4))
  const calendar = useCalendar(year)
  const { t: tf } = useTranslation('fleet')
  const { t: tn } = useTranslation('notify')
  const { t: ti } = useTranslation('iam')
  const makers = useManufacturers()
  const models = useModels()
  const nid = rules.data?.find((r) => r.code === 'MAX_REG_PER_NID')?.current?.value as
    { limit: number; mode: string } | undefined
  const reg = fees.data?.find((f) => f.code === 'REG_2P')?.current

  return (
    <div className="grid gap-4">
      <NidLimitCard />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <HubCard
          to="/settings/plate"
          icon={Hash}
          title={t('plate.hub.title')}
          summary={t('plate.hub.summary')}
        />
        <HubCard
          to="/settings/card"
          icon={Hash}
          title={t('card.hub.title')}
          summary={t('card.hub.summary')}
        />
        <HubCard
          to="/settings/rules"
          icon={Scale}
          title={t('hub.rules.title')}
          summary={t('hub.rules.summary', { count: formatNumber(rules.data?.length ?? 0, lang) })}
        />
        <HubCard
          to="/settings/fees"
          icon={Wallet}
          title={t('hub.fees.title')}
          summary={
            reg
              ? t('hub.fees.summary', { amount: formatMoney(reg.amount, lang) })
              : t('hub.fees.none')
          }
        />
        <HubCard
          to="/settings/tax"
          icon={Percent}
          title={t('tax.hub.title')}
          summary={t('tax.hub.summary')}
        />
        <HubCard
          to="/settings/number-format"
          icon={Hash}
          title={t('numberFormat.hub.title')}
          summary={t('numberFormat.hub.summary')}
        />
        <HubCard
          to="/settings/rules"
          icon={ShieldAlert}
          title={t('hub.nid.title')}
          summary={
            nid
              ? t('hub.nid.summary', {
                  limit: formatNumber(nid.limit, lang),
                  mode: t(`nid.${nid.mode}`),
                })
              : '—'
          }
        />
        <HubCard
          to="/settings/calendar"
          icon={CalendarDays}
          title={t('hub.calendar.title')}
          summary={t('hub.calendar.summary', {
            count: formatNumber(calendar.data?.exceptions.length ?? 0, lang),
            year: formatNumber(year, lang).replace(/,/g, ''),
          })}
        />
        <HubCard
          to="/settings/geography"
          icon={MapPinned}
          title={t('hub.geography.title')}
          summary={t('hub.geography.summary')}
        />
        <HubCard
          to="/settings/fleet"
          icon={Bike}
          title={tf('hub.title')}
          summary={tf('hub.summary', {
            makers: formatNumber(makers.data?.length ?? 0, lang),
            models: formatNumber(models.data?.length ?? 0, lang),
          })}
        />
        <Can perm="chassis.view">
          <HubCard
            to="/settings/chassis"
            icon={Boxes}
            title={tf('chassis.hubTitle')}
            summary={tf('chassis.hubSummary')}
          />
        </Can>
        <HubCard
          to="/settings/offices"
          icon={Building2}
          title={t('hub.offices.title')}
          summary={t('hub.offices.summary')}
        />
        <HubCard
          to="/settings/notifications"
          icon={Bell}
          title={tn('hub.title')}
          summary={tn('hub.summary')}
        />
        <HubCard
          to="/settings/notifications/matrix"
          icon={Bell}
          title={tn('matrix.hub')}
          summary={tn('matrix.hubSummary')}
        />
        <HubCard
          to="/settings/signatory"
          icon={PenLine}
          title={ti('signatory.hub')}
          summary={ti('signatory.hubSummary')}
        />
        <HubCard
          to="/settings/policies"
          icon={Workflow}
          title={t('hub.policies.title')}
          summary={t('hub.policies.summary')}
        />
      </div>
    </div>
  )
}

const TABS: SettingOwner[] = ['DSCC', 'POLICE', 'SYSTEM']

/**
 * Settings & rules (W1.2): three tabs, one per owner. A tab shows only when the signed-in user may
 * change something in it (the API lists nothing else); the DSCC tab also holds the existing cards.
 */
export default function SettingsHubPage() {
  const { t } = useTranslation('settings')
  const access = useAccess()
  const overview = useSettingsOverview()
  const owned = new Set(overview.data?.owners ?? [])
  const visible = TABS.filter((o) =>
    o === 'DSCC' ? access.has('page.settings') || owned.has(o) : owned.has(o),
  )
  const [chosen, setChosen] = useState<SettingOwner | null>(null)
  const current = chosen && visible.includes(chosen) ? chosen : visible[0]
  return (
    <div className="grid gap-4">
      <PageHeader title={t('hub.title')} subtitle={t('hub.subtitle')} />
      {visible.length > 1 ? (
        <div role="tablist" aria-label={t('hub.tabs')} className="flex flex-wrap gap-2">
          {visible.map((o) => (
            <button
              key={o}
              type="button"
              role="tab"
              aria-selected={o === current}
              onClick={() => setChosen(o)}
              className={`min-h-11 rounded-md border px-4 font-medium ${
                o === current ? 'border-brand bg-brand text-white' : 'border-line bg-surface'
              }`}
            >
              {t(`hub.tab.${o}`)}
            </button>
          ))}
        </div>
      ) : null}
      {current === 'DSCC' ? (
        <>
          <Can perm="page.settings">
            <DsccCards />
          </Can>
          <RegistrySettings owner="DSCC" />
        </>
      ) : null}
      {current === 'POLICE' ? (
        <>
          <Can perm="settings.police.enforcement">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <HubCard
                to="/settings/offences"
                icon={Gavel}
                title={t('offences.title')}
                summary={t('offences.hubSummary')}
              />
            </div>
          </Can>
          <RegistrySettings owner="POLICE" />
        </>
      ) : null}
      {current === 'SYSTEM' ? <RegistrySettings owner="SYSTEM" /> : null}
    </div>
  )
}
