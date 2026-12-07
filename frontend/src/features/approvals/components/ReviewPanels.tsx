import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/shared/components/ui/dialog'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useChangeGarage,
  useGarageOptions,
  useRecheck,
  type StaffTracker,
} from '../api/approvalApi'

const CHECK_VARIANT: Record<string, ChipVariant> = {
  PASS: 'good',
  WARN: 'warning',
  FAIL: 'critical',
  SKIPPED: 'neutral',
}

/** Rule 4(3): when the registration fee was paid, the day the decision is due and the working days
 * left (red once past). Before the fee is paid it says the clock has not started. */
export function ClockPanel({ clock }: { clock: StaffTracker['clock'] }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  if (!clock.formally_received_on || !clock.legal_due_on)
    return <p className="m-0 text-sm text-muted">{t('clock.notStarted')}</p>
  const left = clock.days_left ?? 0
  return (
    <div className="grid gap-1 text-sm" data-testid="clock-panel">
      <span>
        {t('clock.received')}: <strong>{formatDate(clock.formally_received_on, lang)}</strong>
      </span>
      <span>
        {t('clock.due')}: <strong>{formatDate(clock.legal_due_on, lang)}</strong> ·{' '}
        {t('clock.allowed', { n: formatNumber(clock.sla_days, lang) })}
      </span>
      <StatusChip variant={left < 0 ? 'critical' : left <= 5 ? 'warning' : 'good'}>
        {left >= 0
          ? t('clock.left', { n: formatNumber(left, lang) })
          : t('clock.overdue', { n: formatNumber(-left, lang) })}
      </StatusChip>
    </div>
  )
}

/** X9.4: who the application is waiting for, since when, and what the citizen sees as the next
 * step (the same answer as on the citizen's page), so an officer can tell a caller what is pending. */
export function WaitingPanel({ tracker }: { tracker: StaffTracker }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const who = tracker.waiting_for.party
  return (
    <div className="grid gap-1 text-sm" data-testid="waiting-panel">
      <span>
        {t('waiting.for')}: <strong>{t(`waiting.party.${who}`)}</strong>
        {tracker.waiting_for.since ? (
          <>
            {' '}
            · {t('waiting.since')} {formatDate(tracker.waiting_for.since, lang)}
          </>
        ) : null}
      </span>
      <span className="text-muted">
        {t('waiting.citizenSees')}:{' '}
        {lang === 'bn' ? tracker.next_step.title_bn : tracker.next_step.title_en}
      </span>
    </div>
  )
}

/** The automatic checks with their latest result and a button to run them again (they were last
 * run at submit; the straight-through setting reads them fresh at the verification step). */
export function ChecksPanel({
  applicationId,
  checks,
  canRerun,
}: {
  applicationId: string
  checks: NonNullable<StaffTracker['checks']>
  canRerun: boolean
}) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const apiError = useApiError()
  const rerun = useRecheck(applicationId)
  const last = checks.map((c) => c.run_at).sort()[checks.length - 1]
  return (
    <div className="grid gap-2" data-testid="checks-panel">
      {checks.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('autochecks.none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {checks.map((c) => (
            <li key={c.code} className="flex flex-wrap items-center gap-2 text-sm">
              <span>{t(`autochecks.code.${c.code}`, { defaultValue: c.code })}</span>
              <StatusChip variant={CHECK_VARIANT[c.status] ?? 'neutral'}>
                {t(`autochecks.status.${c.status}`)}
              </StatusChip>
            </li>
          ))}
        </ul>
      )}
      {last ? (
        <p className="m-0 text-xs text-muted">
          {t('autochecks.stale', { at: formatDate(last, lang) })}
        </p>
      ) : null}
      {canRerun ? (
        <Button
          variant="outline"
          className="min-h-11 w-fit"
          disabled={rerun.isPending}
          onClick={() =>
            rerun.mutate(undefined, {
              onSuccess: () => toast.success(t('autochecks.rerun_done')),
              onError: (e) => toast.error(apiError(e)),
            })
          }
        >
          {t('autochecks.rerun')}
        </Button>
      ) : null}
    </div>
  )
}

/** Every status the application went through, who moved it and why (officers only). */
export function HistoryPanel({ history }: { history: StaffTracker['history'] }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  return (
    <ol className="m-0 grid list-none gap-2 p-0 text-sm" data-testid="history-panel">
      {history.map((h, i) => (
        <li key={`${h.state}-${i}`} className="grid gap-0.5 border-s-2 border-line ps-3">
          <strong>{lang === 'bn' ? h.label.bn : h.label.en}</strong>
          <span className="text-xs text-muted">
            {formatDate(h.at, lang)} ·{' '}
            {h.actor ? t('history.by', { name: h.actor }) : t('history.system')}
          </span>
          {h.note ? <span className="text-xs">{h.note}</span> : null}
        </li>
      ))}
    </ol>
  )
}

/** The verification officer's "Change garage" (permission `application.change_garage`). */
export function GarageChange({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const apiError = useApiError()
  const [open, setOpen] = useState(false)
  const [garage, setGarage] = useState('')
  const [reason, setReason] = useState('')
  const [search, setSearch] = useState('')
  const options = useGarageOptions(applicationId, open, search)
  const change = useChangeGarage(applicationId)
  return (
    <Can perm="application.change_garage">
      <Button variant="outline" className="min-h-11 w-fit" onClick={() => setOpen(true)}>
        {t('garage.change')}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('garage.title')}</DialogTitle>
          </DialogHeader>
          <p className="m-0 text-sm text-muted">{t('garage.help')}</p>
          <TextField
            label={t('garage.search')}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Field label={t('garage.pick')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={garage}
                onChange={(e) => setGarage(e.target.value)}
              >
                <option value="" />
                {(options.data ?? []).map((g) => (
                  <option key={g.id} value={g.id}>
                    {t('garage.option', {
                      no: g.garage_no,
                      name: lang === 'bn' ? g.name_bn : g.name_en,
                      ward: formatNumber(g.ward_number, lang),
                      zone: g.zone_code,
                    })}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <TextField
            label={t('garage.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" className="min-h-11" onClick={() => setOpen(false)}>
              {t('garage.cancel')}
            </Button>
            <Button
              className="min-h-11"
              disabled={!garage || !reason.trim() || change.isPending}
              onClick={() =>
                change.mutate(
                  { garage, reason: reason.trim() },
                  {
                    onSuccess: () => {
                      toast.success(t('garage.done'))
                      setOpen(false)
                    },
                    onError: (e) => toast.error(apiError(e)),
                  },
                )
              }
            >
              {t('garage.save')}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </Can>
  )
}
