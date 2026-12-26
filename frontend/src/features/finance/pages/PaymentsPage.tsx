import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { Input } from '@/shared/components/ui/input'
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
  OPEN_STATES,
  type StaffPayment,
  staffReceipt,
  usePayments,
  useRequery,
  useReverse,
  useVerifyDeposit,
} from '../api/paymentApi'
import { useRequestRefund } from '../api/opsApi'
import { PaymentChip } from '../components/PaymentChips'

const CHANNELS = [
  'BKASH',
  'EKPAY',
  'JANATA',
  'DHAKA_BANK',
  'BRAC',
  'MTB',
  'COMMUNITY',
  'SHIMANTO',
  'DBBL_NEXUS',
  'NAGAD',
  'ROCKET',
  'SSLCOMMERZ',
  'BANK',
  'COUNTER',
  'PAY_ORDER',
  'MOCK',
]
const STATUSES = ['INITIATED', 'PENDING', 'SUCCESS', 'FAILED', 'CANCELLED', 'REVERSED']

function Row({ p }: { p: StaffPayment }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const requery = useRequery()
  const reverse = useReverse()
  const verify = useVerifyDeposit()
  const ask = useRequestRefund()
  const [dialog, setDialog] = useState<'reverse' | 'reject' | 'approve' | null>(null)
  const [askOpen, setAskOpen] = useState(false)
  const [amount, setAmount] = useState('')
  const [raw, setRaw] = useState(false)
  const waitingSlip = p.channel === 'BANK' && p.status === 'PENDING'
  const run = (promise: Promise<unknown>, ok: string) =>
    promise.then(() => toast.success(ok)).catch((e: unknown) => toast.error(apiError(e)))
  return (
    <li className="grid gap-2 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{p.payment_no}</span>
        <PaymentChip status={p.status} />
        <span className="text-sm">{t(`pay.channel.${p.channel}`, p.channel)}</span>
        <strong className="ms-auto">{formatMoney(p.amount, lang)}</strong>
      </div>
      <p className="m-0 text-xs text-muted">
        {p.invoice_no}
        {p.payer
          ? ` · ${lang === 'bn' ? p.payer.bn || p.payer.en : p.payer.en || p.payer.bn}`
          : ''}{' '}
        · {formatDate(p.paid_at ?? p.created_at, lang)}
        {p.gateway_txn_id ? ` · ${p.gateway_txn_id}` : ''}
        {p.failure_code ? ` · ${p.failure_code}` : ''}
      </p>
      {waitingSlip ? (
        <p className="m-0 text-sm">
          {p.bank_name} {p.bank_branch} · {t('pay.bank.slipNo')} {p.slip_no}
          {p.slip_date ? ` · ${formatDate(p.slip_date, lang)}` : ''}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {p.receipt ? (
          <Button
            variant="outline"
            size="sm"
            className="min-h-11"
            onClick={() =>
              void staffReceipt(p.receipt?.id ?? '').catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('pay.receipt')} {p.receipt.receipt_no}
          </Button>
        ) : null}
        {OPEN_STATES.includes(p.status) && p.channel !== 'BANK' ? (
          <Can perm="payment.record_counter">
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              disabled={requery.isPending}
              onClick={() => void run(requery.mutateAsync(p.id), t('payments.requeried'))}
            >
              {t('payments.requery')}
            </Button>
          </Can>
        ) : null}
        {waitingSlip ? (
          <Can perm="reconciliation.manage">
            <Button
              size="sm"
              className="min-h-11"
              disabled={verify.isPending}
              onClick={() => setDialog('approve')}
            >
              {t('payments.approve')}
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              onClick={() => setDialog('reject')}
            >
              {t('payments.reject')}
            </Button>
          </Can>
        ) : null}
        {p.status === 'SUCCESS' ? (
          <Can perm="payment.record_counter">
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              onClick={() => setAskOpen(true)}
            >
              {t('refunds.ask')}
            </Button>
          </Can>
        ) : null}
        {p.status === 'SUCCESS' ? (
          <Can perm="payment.reverse">
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              onClick={() => setDialog('reverse')}
            >
              {t('payments.reverse')}
            </Button>
          </Can>
        ) : null}
        {p.raw ? (
          <Button variant="ghost" size="sm" className="min-h-11" onClick={() => setRaw(!raw)}>
            {t('payments.raw')}
          </Button>
        ) : null}
      </div>
      {raw && p.raw ? (
        <pre className="m-0 max-h-60 overflow-auto rounded-lg bg-muted/20 p-2 text-xs" dir="ltr">
          {JSON.stringify(p.raw, null, 2)}
        </pre>
      ) : null}
      {askOpen ? (
        <ConfirmDialog
          open
          requireReason
          title={t('refunds.askTitle', { no: p.payment_no })}
          description={t('refunds.askHelp')}
          confirmLabel={t('refunds.ask')}
          onCancel={() => setAskOpen(false)}
          onConfirm={(reason) => {
            const part = amount.trim()
            setAskOpen(false)
            setAmount('')
            void run(
              ask.mutateAsync({ payment_id: p.id, reason, ...(part ? { amount: part } : {}) }),
              t('refunds.asked'),
            )
          }}
        >
          <label className="grid gap-1.5 text-sm">
            {t('refunds.amountLabel', { total: formatMoney(p.amount, lang) })}
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="w-full rounded-md border border-line bg-surface p-2 text-ink"
            />
          </label>
        </ConfirmDialog>
      ) : null}
      {dialog === 'approve' ? (
        <ConfirmDialog
          open
          title={t('payments.approveTitle', { no: p.payment_no })}
          description={t('payments.approveHelp', { amount: formatMoney(p.amount, lang) })}
          confirmLabel={t('payments.approve')}
          onCancel={() => setDialog(null)}
          onConfirm={() => {
            setDialog(null)
            void run(verify.mutateAsync({ id: p.id, approve: true }), t('payments.verified'))
          }}
        />
      ) : null}
      {dialog === 'reverse' || dialog === 'reject' ? (
        <ConfirmDialog
          open
          requireReason
          destructive
          title={t(dialog === 'reverse' ? 'payments.reverseTitle' : 'payments.rejectTitle', {
            no: p.payment_no,
          })}
          description={t(dialog === 'reverse' ? 'payments.reverseHelp' : 'payments.rejectHelp')}
          confirmLabel={t(dialog === 'reverse' ? 'payments.reverse' : 'payments.reject')}
          onCancel={() => setDialog(null)}
          onConfirm={(reason) => {
            const which = dialog
            setDialog(null)
            void run(
              which === 'reverse'
                ? reverse.mutateAsync({ id: p.id, reason })
                : verify.mutateAsync({ id: p.id, approve: false, reason }),
              t(which === 'reverse' ? 'payments.reversed' : 'payments.rejected'),
            )
          }}
        />
      ) : null}
    </li>
  )
}

/** Payments list (officer): filters, the bank-slip verification queue, requery and reversal. */
export default function PaymentsPage() {
  const { t } = useTranslation('finance')
  const apiError = useApiError()
  const [f, setF] = useState({ channel: '', status: '', search: '', queue: false, page: 1 })
  const q = usePayments({
    channel: f.channel,
    status: f.status,
    search: f.search,
    awaiting_verification: f.queue,
    page: f.page,
  })
  usePageGuard(q.error, f.page, (page) => setF({ ...f, page }))
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('payments.title')}
        subtitle={t('payments.subtitle')}
        actions={
          <Can perm="payment.record_counter">
            <Link to="/payments/counter" className="underline">
              {t('payments.counterLink')}
            </Link>
          </Can>
        }
      />
      <div className="grid gap-3 rounded-2xl border border-line bg-surface p-3 sm:grid-cols-4">
        <Field label={t('payments.channel')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.channel}
              onChange={(e) => setF({ ...f, channel: e.target.value, page: 1 })}
            >
              <option value="">{t('payments.all')}</option>
              {CHANNELS.map((c) => (
                <option key={c} value={c}>
                  {t(`pay.channel.${c}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('payments.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.status}
              onChange={(e) => setF({ ...f, status: e.target.value, page: 1 })}
            >
              <option value="">{t('payments.all')}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`pay.status.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('payments.search')}
          value={f.search}
          onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })}
        />
        <label className="flex items-center gap-2 self-end pb-2 text-sm">
          <input
            type="checkbox"
            checked={f.queue}
            onChange={(e) => setF({ ...f, queue: e.target.checked, page: 1 })}
          />
          {t('payments.queue')}
        </label>
      </div>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError || !q.data ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : q.data.results.length === 0 ? (
        <EmptyState title={t('payments.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('payments.title')}>
          {q.data.results.map((p) => (
            <Row key={p.id} p={p} />
          ))}
        </ul>
      )}
      <Pager
        total={q.data?.count ?? 0}
        page={f.page}
        onPageChange={(page) => setF({ ...f, page })}
      />
    </div>
  )
}
