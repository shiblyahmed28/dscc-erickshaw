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
  Globe,
  Palette,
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
import { MODULES, type ModuleCode } from '@/apps/officer/menu'
import { useAccess } from '@/shared/auth/useAccess'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useManufacturers, useModels } from '@/features/vehicles/api/vehicleApi'
import { useCalendar, useFees, useRules, useSettingsOverview } from '../api/settingsApi'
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

interface ModuleCard extends CardProps {
  module: ModuleCode
  show?: boolean
}

/** The modules that have a card of their own among the structured settings. */
const CARD_MODULES: ModuleCode[] = ['registration', 'manufacturer', 'finance', 'administration']

/** The structured settings of one module (regulated values, fees, the calendar, geography,
 * offices and the pages of the structured settings). Shown with `page.settings`. */
function DsccCards({ module }: { module: ModuleCode }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const access = useAccess()
  const rules = useRules()
  const fees = useFees()
  const year = Number(todayDhaka().slice(0, 4))
  const calendar = useCalendar(year)
  const { t: tf } = useTranslation('fleet')
  const { t: tn } = useTranslation('notify')
  const { t: ti } = useTranslation('iam')
  const { t: th } = useTranslation('homepage')
  const makers = useManufacturers()
  const models = useModels()
  const nid = rules.data?.find((r) => r.code === 'MAX_REG_PER_NID')?.current?.value as
    { limit: number; mode: string } | undefined
  const reg = fees.data?.find((f) => f.code === 'REG_2P')?.current

  const cards: ModuleCard[] = [
    {
      module: 'registration',
      to: '/settings/plate',
      icon: Hash,
      title: t('plate.hub.title'),
      summary: t('plate.hub.summary'),
    },
    {
      module: 'registration',
      to: '/settings/card',
      icon: Hash,
      title: t('card.hub.title'),
      summary: t('card.hub.summary'),
    },
    {
      module: 'registration',
      to: '/settings/number-format',
      icon: Hash,
      title: t('numberFormat.hub.title'),
      summary: t('numberFormat.hub.summary'),
    },
    {
      module: 'registration',
      to: '/settings/rules',
      icon: ShieldAlert,
      title: t('hub.nid.title'),
      summary: nid
        ? t('hub.nid.summary', {
            limit: formatNumber(nid.limit, lang),
            mode: t(`nid.${nid.mode}`),
          })
        : '—',
    },
    {
      module: 'manufacturer',
      to: '/settings/fleet',
      icon: Bike,
      title: tf('hub.title'),
      summary: tf('hub.summary', {
        makers: formatNumber(makers.data?.length ?? 0, lang),
        models: formatNumber(models.data?.length ?? 0, lang),
      }),
    },
    {
      module: 'manufacturer',
      to: '/settings/chassis',
      icon: Boxes,
      title: tf('chassis.hubTitle'),
      summary: tf('chassis.hubSummary'),
      show: access.has('chassis.view'),
    },
    {
      module: 'finance',
      to: '/settings/fees',
      icon: Wallet,
      title: t('hub.fees.title'),
      summary: reg
        ? t('hub.fees.summary', { amount: formatMoney(reg.amount, lang) })
        : t('hub.fees.none'),
    },
    {
      module: 'finance',
      to: '/settings/tax',
      icon: Percent,
      title: t('tax.hub.title'),
      summary: t('tax.hub.summary'),
    },
    {
      module: 'administration',
      to: '/settings/rules',
      icon: Scale,
      title: t('hub.rules.title'),
      summary: t('hub.rules.summary', { count: formatNumber(rules.data?.length ?? 0, lang) }),
    },
    {
      module: 'administration',
      to: '/settings/calendar',
      icon: CalendarDays,
      title: t('hub.calendar.title'),
      summary: t('hub.calendar.summary', {
        count: formatNumber(calendar.data?.exceptions.length ?? 0, lang),
        year: formatNumber(year, lang).replace(/,/g, ''),
      }),
    },
    {
      module: 'administration',
      to: '/settings/geography',
      icon: MapPinned,
      title: t('hub.geography.title'),
      summary: t('hub.geography.summary'),
    },
    {
      module: 'administration',
      to: '/settings/offices',
      icon: Building2,
      title: t('hub.offices.title'),
      summary: t('hub.offices.summary'),
    },
    {
      module: 'administration',
      to: '/settings/notifications',
      icon: Bell,
      title: tn('hub.title'),
      summary: tn('hub.summary'),
    },
    {
      module: 'administration',
      to: '/settings/notifications/matrix',
      icon: Bell,
      title: tn('matrix.hub'),
      summary: tn('matrix.hubSummary'),
    },
    {
      module: 'administration',
      to: '/settings/signatory',
      icon: PenLine,
      title: ti('signatory.hub'),
      summary: ti('signatory.hubSummary'),
    },
    {
      module: 'administration',
      to: '/settings/appearance',
      icon: Palette,
      title: t('appearance.title'),
      summary: t('appearance.hubSummary'),
      show: access.has('appearance.manage'),
    },
    {
      module: 'administration',
      to: '/settings/homepage',
      icon: Globe,
      title: th('title'),
      summary: th('hubSummary'),
      show: access.has('homepage.manage'),
    },
    {
      module: 'administration',
      to: '/settings/policies',
      icon: Workflow,
      title: t('hub.policies.title'),
      summary: t('hub.policies.summary'),
    },
  ]

  return (
    <div className="grid gap-4">
      {module === 'registration' ? <NidLimitCard /> : null}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cards
          .filter((c) => c.module === module && c.show !== false)
          .map((c) => (
            <HubCard key={c.title} to={c.to} icon={c.icon} title={c.title} summary={c.summary} />
          ))}
      </div>
    </div>
  )
}

/**
 * Settings & rules (W1.2, X3.5): one tab per module. A tab shows only when the signed-in user
 * has something in it: a setting they may change (the API lists nothing else) or one of the
 * structured pages. Who only reads the settings pages (`page.settings`) finds those cards and
 * nothing to change.
 */
export default function SettingsHubPage() {
  const { t } = useTranslation('settings')
  const { t: tn } = useTranslation('nav')
  const access = useAccess()
  const overview = useSettingsOverview()
  const offences = access.has('settings.police.enforcement')
  const appearance = access.hasAny('appearance.manage', 'homepage.manage')
  const pages = access.has('page.settings')
  const changeable = new Set(
    (overview.data?.settings ?? []).filter((e) => !e.managed).map((e) => e.module),
  )
  const visible = MODULES.filter(
    (m) =>
      changeable.has(m) ||
      (pages && CARD_MODULES.includes(m)) ||
      (offences && m === 'enforcement') ||
      (appearance && m === 'administration'),
  )
  const [chosen, setChosen] = useState<ModuleCode | null>(null)
  const current = chosen && visible.includes(chosen) ? chosen : visible[0]
  return (
    <div className="grid gap-4">
      <PageHeader title={t('hub.title')} subtitle={t('hub.subtitle')} />
      {visible.length > 1 ? (
        <div role="tablist" aria-label={t('hub.tabs')} className="flex flex-wrap gap-2">
          {visible.map((m) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={m === current}
              onClick={() => setChosen(m)}
              className={`min-h-11 rounded-md border px-4 font-medium ${
                m === current ? 'border-brand bg-brand text-white' : 'border-line bg-surface'
              }`}
            >
              {tn(`group.${m}`)}
            </button>
          ))}
        </div>
      ) : null}
      {current ? (
        <div key={current} className="grid gap-4">
          {pages && CARD_MODULES.includes(current) ? <DsccCards module={current} /> : null}
          {offences && current === 'enforcement' ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <HubCard
                to="/settings/offences"
                icon={Gavel}
                title={t('offences.title')}
                summary={t('offences.hubSummary')}
              />
            </div>
          ) : null}
          {changeable.has(current) ? <RegistrySettings module={current} /> : null}
        </div>
      ) : null}
    </div>
  )
}
