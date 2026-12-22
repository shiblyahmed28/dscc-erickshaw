import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Can } from '@/shared/auth/Can'
import { useMe } from '@/shared/auth/useMe'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRuleActions, useRules } from '../api/settingsApi'
import { addDays, todayDhaka } from '../lib/dates'
import { ChangeVersionDialog } from './ChangeVersionDialog'

type Mode = 'WARN' | 'BLOCK'
const CODE = 'MAX_REG_PER_NID'

/** The per-NID registration limit and its WARN / BLOCK switch (BUSINESS_RULES §6). */
export function NidLimitCard() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const rules = useRules()
  const me = useMe()
  const actions = useRuleActions()
  const [open, setOpen] = useState(false)
  const row = rules.data?.find((r) => r.code === CODE)
  const current = row?.current
  if (!row || !current) return null

  const value = current.value as { limit: number; mode: Mode }
  const other: Mode = value.mode === 'WARN' ? 'BLOCK' : 'WARN'
  const today = todayDhaka()
  const startedToday = current.effective_from === today
  const first = startedToday ? addDays(today, 1) : today
  const next = row.next?.value as { limit: number; mode: Mode } | undefined

  const payload = { limit: value.limit, mode: other }
  return (
    <section
      aria-label={t('nid.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="m-0 text-lg font-semibold">{t('nid.title')}</h3>
        <StatusChip variant={value.mode === 'BLOCK' ? 'critical' : 'warning'}>
          {t(`nid.${value.mode}`)}
        </StatusChip>
      </div>
      <div className="grid gap-x-6 gap-y-1 sm:grid-cols-3">
        <dl className="contents m-0">
          <div>
            <dt className="text-[12.5px] text-muted">{t('nid.limit')}</dt>
            <dd className="m-0 text-xl font-semibold">{formatNumber(value.limit, lang)}</dd>
          </div>
          <div>
            <dt className="text-[12.5px] text-muted">{t('nid.mode')}</dt>
            <dd className="m-0">{t(`nid.${value.mode}`)}</dd>
          </div>
        </dl>
        <div className="text-[12.5px] text-muted">
          {t('nid.since', { date: formatDate(current.effective_from, lang) })}
        </div>
      </div>
      <p className="m-0 text-sm">
        {t(value.mode === 'WARN' ? 'nid.warnExplain' : 'nid.blockExplain')}
      </p>
      {row.next && next ? (
        <p className="m-0 text-sm text-muted">
          {t('nid.scheduled', {
            mode: t(`nid.${next.mode}`),
            date: formatDate(row.next.effective_from, lang),
          })}
        </p>
      ) : null}
      {startedToday ? (
        <p className="m-0 text-[12.5px] text-muted">{t('nid.tomorrowNote')}</p>
      ) : null}
      <Can perm="settings.rules_manage">
        <div>
          <Button variant="outline" onClick={() => setOpen(true)}>
            {t('nid.switchTo', { mode: t(`nid.${other}`) })}
          </Button>
        </div>
      </Can>
      <ChangeVersionDialog
        open={open}
        title={t('nid.switchTitle', { mode: t(`nid.${other}`) })}
        description={t(other === 'BLOCK' ? 'nid.blockExplain' : 'nid.warnExplain')}
        initialDate={first}
        minDate={first}
        isSuperAdmin={me.data?.is_super_admin === true}
        valueValid
        preview={async (i) => (await actions.change(CODE, { ...i, value: payload }, true)).plan}
        submit={(i) => actions.change(CODE, { ...i, value: payload }, false)}
        successMessage={t('rules.saved')}
        onClose={() => setOpen(false)}
      >
        <p className="m-0 rounded-md bg-soft p-3 text-sm">
          {formatNumber(value.limit, lang)} · {t(`nid.${other}`)}
        </p>
      </ChangeVersionDialog>
    </section>
  )
}
