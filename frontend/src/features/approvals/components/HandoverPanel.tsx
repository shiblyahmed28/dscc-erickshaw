import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useHandover, useHandoverAction, type HandoverRow } from '../api/approvalApi'
import { toAsciiDigits } from '@/shared/i18n/format'

function LogRow({ row }: { row: HandoverRow }) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  return (
    <li className="grid gap-0.5 border-s-2 border-line ps-3 text-sm">
      <span>
        <StatusChip variant={row.status === 'DELIVERED' ? 'good' : 'neutral'}>
          {t(`handover.status.${row.status}`)}
        </StatusChip>{' '}
        {t(`handover.channel.${row.channel}`)} · {row.target_hint}
      </span>
      <span className="text-xs text-muted">
        {formatDate(row.started_at, lang)} ·{' '}
        {(lang === 'bn' && row.started_by_bn) || row.started_by}
        {row.delivered_at
          ? ` → ${formatDate(row.delivered_at, lang)} · ${(lang === 'bn' && row.delivered_by_bn) || row.delivered_by}`
          : ''}
      </span>
      {row.status === 'DELIVERED' ? (
        <span className="text-xs">
          {[...row.items.map((i) => t(`handover.item.${i}`)), row.other_items]
            .filter(Boolean)
            .join(', ')}
        </span>
      ) : null}
      {row.resend_count || row.wrong_tries ? (
        <span className="text-xs text-muted">
          {t('handover.counts', {
            resent: formatNumber(row.resend_count, lang),
            wrong: formatNumber(row.wrong_tries, lang),
          })}
        </span>
      ) : null}
    </li>
  )
}

/** The collection desk's handover (permission `registration.handover`): choose where the code goes,
 * ask the owner for it, tick what was handed over, verify. The step cannot be approved any other
 * way (gate HANDED_OVER). */
export function HandoverPanel({ registrationId }: { registrationId: string }) {
  const { t } = useTranslation('approvals')
  const apiError = useApiError()
  const q = useHandover(registrationId)
  const act = useHandoverAction(registrationId)
  const [chosen, setChannel] = useState<'EMAIL' | 'SMS' | null>(null)
  const [code, setCode] = useState('')
  const [items, setItems] = useState<string[]>([])
  const [others, setOthers] = useState('')
  if (q.isLoading || !q.data) return <LoadingState />
  const h = q.data
  // SMS unless the owner has no mobile number: a channel without a contact cannot send
  const channel = chosen ?? (h.contacts.SMS ? 'SMS' : 'EMAIL')
  const run = (action: 'start' | 'resend' | 'verify' | 'cancel', body?: Record<string, unknown>) =>
    act.mutate(
      { action, ...(body ? { body } : {}) },
      {
        onSuccess: () => {
          toast.success(t(`handover.done.${action}`))
          if (action === 'verify') setCode('')
        },
        onError: (e) => toast.error(apiError(e)),
      },
    )
  return (
    <div className="grid gap-3" data-testid="handover-panel">
      {h.delivered && h.collection.state === 'PARTIAL' ? (
        <p className="m-0 text-sm font-semibold text-warn" role="status">
          {t('handover.partial', {
            items: h.collection.missing.map((i) => t(`handover.item.${i}`)).join(', '),
          })}
        </p>
      ) : h.delivered ? (
        <p className="m-0 text-sm font-semibold">{t('handover.delivered')}</p>
      ) : null}
      {h.can_start ? (
        <div className="grid gap-2">
          <p className="m-0 text-sm text-muted">{t('handover.startHelp')}</p>
          <Field label={t('handover.channelLabel')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={channel}
                onChange={(e) => setChannel(e.target.value as 'EMAIL' | 'SMS')}
              >
                {(['SMS', 'EMAIL'] as const).map((c) => (
                  <option key={c} value={c} disabled={!h.contacts[c]}>
                    {t(`handover.channel.${c}`)} · {h.contacts[c] ?? t('handover.noContact')}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Button
            className="min-h-11 w-fit"
            disabled={act.isPending || !h.contacts[channel]}
            onClick={() => run('start', { channel })}
          >
            {t('handover.send')}
          </Button>
        </div>
      ) : null}
      {h.current ? (
        <div className="grid gap-2">
          <p className="m-0 text-sm">
            {t('handover.sentTo', {
              channel: t(`handover.channel.${h.current.channel}`),
              hint: h.current.target_hint,
            })}
          </p>
          <fieldset className="grid gap-1 border-0 p-0">
            <legend className="mb-1 text-sm font-semibold">{t('handover.items')}</legend>
            {h.items_available.map((i) => (
              <label key={i} className="flex min-h-11 items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="size-5"
                  checked={items.includes(i)}
                  onChange={() =>
                    setItems((cur) => (cur.includes(i) ? cur.filter((x) => x !== i) : [...cur, i]))
                  }
                />
                {t(`handover.item.${i}`)}
              </label>
            ))}
          </fieldset>
          <TextField
            label={t('handover.others')}
            value={others}
            onChange={(e) => setOthers(e.target.value)}
          />
          <TextField
            label={t('handover.code')}
            inputMode="numeric"
            autoComplete="one-time-code"
            dir="ltr"
            value={code}
            onChange={(e) => setCode(toAsciiDigits(e.target.value).replace(/\D/g, '').slice(0, 8))}
          />
          <div className="flex flex-wrap gap-2">
            <Button
              className="min-h-11"
              disabled={act.isPending || code.length < 4 || (items.length === 0 && !others.trim())}
              onClick={() => run('verify', { code, items, other_items: others })}
            >
              {t('handover.verify')}
            </Button>
            <Button
              variant="outline"
              className="min-h-11"
              disabled={act.isPending}
              onClick={() => run('resend')}
            >
              {t('handover.resend')}
            </Button>
            <Button
              variant="ghost"
              className="min-h-11"
              disabled={act.isPending}
              onClick={() => run('cancel', { reason: t('handover.cancelReason') })}
            >
              {t('handover.cancel')}
            </Button>
          </div>
        </div>
      ) : null}
      {h.log.length > 0 ? (
        <ol className="m-0 grid list-none gap-2 p-0" aria-label={t('handover.log')}>
          {h.log.map((r) => (
            <LogRow key={r.id} row={r} />
          ))}
        </ol>
      ) : null}
    </div>
  )
}

/** The handover on the application's own page: a duplicate plate or Blue Book has no collection
 * step (so no task to open), and the rest of a partly collected registration comes later. */
export function CollectionPanel({
  applicationId,
  registrationId,
  state,
}: {
  applicationId: string
  registrationId: string
  state: string
}) {
  const { t } = useTranslation('approvals')
  const q = useHandover(registrationId)
  const h = q.data
  if (!h) return null
  if (h.application_id === applicationId) {
    if (!h.can_start && !h.current && !h.delivered) {
      return <p className="m-0">{t('handover.notPrinted')}</p>
    }
    return <HandoverPanel registrationId={registrationId} />
  }
  if (state !== 'READY_FOR_COLLECTION')
    return <p className="m-0">{t('handover.status.DELIVERED')}</p>
  if (!h.application_id) return null
  return (
    <p className="m-0">
      {t('handover.otherFirst')}{' '}
      <Link className="font-semibold underline" to={`/applications/${h.application_id}`}>
        {h.application_no}
      </Link>
    </p>
  )
}
