import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useApplicationInvoices, usePayees } from '../api/financeApi'
import { type StaffPayment, staffReceipt, usePayments } from '../api/paymentApi'
import type { Invoice } from '../types'
import { InvoiceChip } from './InvoiceChips'
import { RecordPaymentForm } from './RecordPaymentForm'

const OPEN = ['UNPAID', 'PARTIAL']

function Receipts({ invoice }: { invoice: Invoice }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const found = usePayments({ search: invoice.invoice_no, status: 'SUCCESS' })
  const rows = (found.data?.results ?? []).filter((p) => p.invoice_id === invoice.id && p.receipt)
  if (!found.isSuccess) return <LoadingState />
  if (rows.length === 0) return <p className="m-0 text-sm text-muted">{t('panel.noReceipt')}</p>
  return (
    <ul className="m-0 flex list-none flex-wrap gap-2 p-0">
      {rows.map((p) => (
        <li key={p.id}>
          <Button
            size="sm"
            variant="outline"
            className="min-h-11"
            onClick={() =>
              void staffReceipt(p.receipt?.id ?? '').catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('counter.printReceipt')} {p.receipt?.receipt_no} · {formatMoney(p.amount, lang)}
          </Button>
        </li>
      ))}
    </ul>
  )
}

/** Every invoice of an application, whatever its stage (form, fitness, registration fee, requests)
 * with its status, and for an operator the way to take the payment without leaving the screen
 * (X2.3). Receipts print from here. Shown to staff who may open the revenue pages. */
export function ApplicationPaymentsPanel({ applicationId }: { applicationId: string }) {
  return (
    <Can perm="page.revenue">
      <Panel applicationId={applicationId} />
    </Can>
  )
}

function Panel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const invoices = useApplicationInvoices(applicationId)
  const payees = usePayees()
  const [openId, setOpenId] = useState<string | null>(null)
  const [receiptsOf, setReceiptsOf] = useState<string | null>(null)
  const [last, setLast] = useState<StaffPayment | 'paid' | null>(null)
  const apiError = useApiError()
  if (invoices.isLoading) return <LoadingState />
  const rows = invoices.data?.results ?? []
  if (rows.length === 0) return <p className="m-0 text-sm text-muted">{t('panel.none')}</p>
  return (
    <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('panel.title')}>
      {rows.map((inv) => {
        const open = OPEN.includes(inv.status)
        const may = payees.data?.payees.find((p) => p.code === inv.payee.code)?.may_record
        return (
          <li
            key={inv.id}
            data-testid={`pay-${inv.id}`}
            className="grid gap-2 rounded-xl border border-line bg-surface p-3"
          >
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-mono text-sm">{inv.invoice_no}</span>
              <span className="text-sm text-muted">{t(`kind.${inv.kind}`)}</span>
              <span className="text-sm">
                {lang === 'bn' ? inv.payee.name_bn : inv.payee.name_en || inv.payee.name_bn}
              </span>
              <InvoiceChip status={inv.status} overdue={inv.is_overdue} />
              <span className="ms-auto font-semibold">
                {formatMoney(open ? inv.balance : inv.total, lang)}
              </span>
              {open ? (
                <Can perm="payment.record_counter">
                  <Button
                    size="sm"
                    className="min-h-11"
                    disabled={may === false}
                    onClick={() => {
                      setLast(null)
                      setOpenId(openId === inv.id ? null : inv.id)
                    }}
                  >
                    {t('panel.record')}
                  </Button>
                </Can>
              ) : null}
              {inv.status === 'PAID' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setReceiptsOf(receiptsOf === inv.id ? null : inv.id)}
                >
                  {t('panel.receipts')}
                </Button>
              ) : null}
            </div>
            {open && may === false ? (
              <p role="status" className="m-0 text-sm text-muted">
                {t('payOrder.notYours')}
              </p>
            ) : null}
            {openId === inv.id && open ? (
              <div className="grid gap-3 border-t border-line pt-3">
                <RecordPaymentForm
                  invoice={{
                    id: inv.id,
                    invoice_no: inv.invoice_no,
                    balance: inv.balance,
                    payee: inv.payee.code,
                    can_mock_pay: inv.can_mock_pay,
                  }}
                  onDone={(p) => {
                    setLast(p ?? 'paid')
                    setOpenId(null)
                  }}
                />
              </div>
            ) : null}
            {last && openId === null && last !== 'paid' && last.invoice_id === inv.id ? (
              <div role="status" className="flex flex-wrap items-center gap-3 text-sm">
                <span>
                  {last.status === 'SUCCESS' ? t('counter.paid') : t('counter.slipWaiting')}
                </span>
                {last.receipt ? (
                  <Button
                    size="sm"
                    className="min-h-11"
                    onClick={() =>
                      void staffReceipt(last.receipt?.id ?? '').catch((e: unknown) =>
                        toast.error(apiError(e)),
                      )
                    }
                  >
                    {t('counter.printReceipt')} {last.receipt.receipt_no}
                  </Button>
                ) : null}
              </div>
            ) : null}
            {receiptsOf === inv.id ? <Receipts invoice={inv} /> : null}
          </li>
        )
      })}
    </ul>
  )
}
