import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { usePageGuard } from '@/shared/hooks/usePageGuard'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type Refund,
  type RefundMethod,
  useDecideRefund,
  usePayoutRefund,
  useRefunds,
} from '../api/opsApi'

const STATUSES = ['REQUESTED', 'APPROVED', 'PAID_OUT', 'DENIED']
const METHODS: RefundMethod[] = ['BANK_TRANSFER', 'SAME_CHANNEL', 'CASH']

function Row({ r }: { r: Refund }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const decide = useDecideRefund()
  const payout = usePayoutRefund()
  const [deny, setDeny] = useState(false)
  const [pay, setPay] = useState({ method: 'BANK_TRANSFER' as RefundMethod, reference: '' })
  const run = (p: Promise<unknown>, ok: string) =>
    p.then(() => toast.success(ok)).catch((e: unknown) => toast.error(apiError(e)))
  return (
    <li className="grid gap-2 rounded-2xl border border-line bg-surface p-4" data-testid="refund">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="font-mono">{r.refund_no}</strong>
        <span className="rounded-full bg-soft px-3 py-1 text-sm">
          {t(`refunds.status.${r.status}`)}
        </span>
      </div>
      <p className="m-0 text-sm">
        {r.invoice_no} · {r.payment_no} ·{' '}
        {t(`pay.channel.${r.channel}`, { defaultValue: r.channel })} ·{' '}
        {formatDate(r.requested_at, lang)}
      </p>
      <p className="m-0 text-2xl font-semibold">{formatMoney(r.amount, lang)}</p>
      <p className="m-0 text-sm text-muted">
        {t('refunds.parts', {
          base: formatMoney(r.base_amount, lang),
          vat: formatMoney(r.vat_amount, lang),
          tax: formatMoney(r.tax_amount, lang),
        })}
      </p>
      <p className="m-0 text-sm">{r.reason}</p>
      {r.decision_note ? <p className="m-0 text-sm text-muted">{r.decision_note}</p> : null}
      {r.status === 'REQUESTED' ? (
        <Can perm="finance.refund_decide">
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              className="min-h-11"
              disabled={decide.isPending}
              onClick={() =>
                void run(
                  decide.mutateAsync({ id: r.id, approve: true, note: '' }),
                  t('refunds.approved'),
                )
              }
            >
              {t('refunds.approve')}
            </Button>
            <Button variant="outline" size="sm" className="min-h-11" onClick={() => setDeny(true)}>
              {t('refunds.deny')}
            </Button>
          </div>
        </Can>
      ) : null}
      {r.status === 'APPROVED' ? (
        <Can perm="reconciliation.manage">
          <div className="grid gap-2 sm:grid-cols-3">
            <select
              aria-label={t('refunds.method')}
              className={selectClass}
              value={pay.method}
              onChange={(e) => setPay({ ...pay, method: e.target.value as RefundMethod })}
            >
              {METHODS.map((m) => (
                <option key={m} value={m}>
                  {t(`refunds.methods.${m}`)}
                </option>
              ))}
            </select>
            <TextField
              label={t('refunds.reference')}
              value={pay.reference}
              onChange={(e) => setPay({ ...pay, reference: e.target.value })}
            />
            <Button
              className="min-h-11 self-end"
              disabled={payout.isPending || !pay.reference.trim()}
              onClick={() =>
                void run(payout.mutateAsync({ id: r.id, ...pay }), t('refunds.paidOut'))
              }
            >
              {t('refunds.recordPayout')}
            </Button>
          </div>
        </Can>
      ) : null}
      {r.status === 'PAID_OUT' ? (
        <p className="m-0 text-sm text-good">
          {t(`refunds.methods.${r.payout_method as RefundMethod}`)} · {r.payout_ref}
        </p>
      ) : null}
      {deny ? (
        <ConfirmDialog
          open
          requireReason
          destructive
          title={t('refunds.denyTitle', { no: r.refund_no })}
          description={t('refunds.denyHelp')}
          confirmLabel={t('refunds.deny')}
          onCancel={() => setDeny(false)}
          onConfirm={(note) => {
            setDeny(false)
            void run(decide.mutateAsync({ id: r.id, approve: false, note }), t('refunds.denied'))
          }}
        />
      ) : null}
    </li>
  )
}

/** Refunds (W3.2): asked on a payment, decided by an administrator, then paid out and recorded. */
export default function RefundsPage() {
  const { t } = useTranslation('finance')
  const apiError = useApiError()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const q = useRefunds(status, page)
  usePageGuard(q.error, page, setPage)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('refunds.title')} subtitle={t('refunds.subtitle')} />
      <label className="grid max-w-xs gap-1 text-sm">
        {t('refunds.filter')}
        <select
          className={selectClass}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value)
            setPage(1)
          }}
        >
          <option value="">{t('payments.all')}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {t(`refunds.status.${s}`)}
            </option>
          ))}
        </select>
      </label>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError || !q.data ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : q.data.results.length === 0 ? (
        <EmptyState title={t('refunds.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('refunds.title')}>
          {q.data.results.map((r) => (
            <Row key={r.id} r={r} />
          ))}
        </ul>
      )}
      <Pager total={q.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}
