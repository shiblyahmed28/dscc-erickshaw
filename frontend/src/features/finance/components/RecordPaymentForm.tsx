import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { FileUpload } from '@/shared/files/FileUpload'
import { Button } from '@/shared/components/ui/button'
import { todayInDhaka } from '@/shared/i18n/today'
import { usePayees, useMockPay } from '../api/financeApi'
import { type StaffPayment, useCounterBank, useCounterCash, usePayOrder } from '../api/paymentApi'

/** The invoice a payment is recorded for. */
export interface PayableInvoice {
  id: string
  invoice_no: string
  balance: string
  payee: string
  /** The server offers the test payment (mobile banking, `PAYMENT_MODE=mock`). */
  can_mock_pay?: boolean
}

/** Take the money for one invoice at the counter: cash with a receipt, a pay order, a bank slip, or
 * the test mobile-banking payment. Used by the counter page and the application's payments panel
 * (X2.3); the API enforces the payee check, the screen only disables what would be refused. */
export function RecordPaymentForm({
  invoice: chosen,
  onDone,
}: {
  invoice: PayableInvoice
  onDone: (payment: StaffPayment | null) => void
}) {
  const { t } = useTranslation('finance')
  const apiError = useApiError()
  const [reference, setReference] = useState('')
  const [slip, setSlip] = useState({
    bank_name: '',
    bank_branch: '',
    slip_no: '',
    slip_date: todayInDhaka(),
  })
  const [order, setOrder] = useState({
    order_no: '',
    bank_name: '',
    bank_branch: '',
    order_date: todayInDhaka(),
  })
  const [scan, setScan] = useState<string | null>(null)
  const cash = useCounterCash()
  const bank = useCounterBank()
  const payOrder = usePayOrder()
  const mockPay = useMockPay()
  const payees = usePayees()
  // may this user record payments for the payee of the invoice? (the API enforces it)
  const mayRecord = payees.data?.payees.find((p) => p.code === chosen.payee)?.may_record
  return (
    <div className="grid gap-4">
      {mayRecord === false ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {t('payOrder.notYours')}
        </p>
      ) : null}
      <div className="grid gap-3">
        <h3 className="m-0 text-base font-semibold">{t('counter.cash')}</h3>
        <TextField
          label={t('counter.reference')}
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
        <Button
          className="min-h-11 justify-self-start"
          disabled={cash.isPending || mayRecord === false}
          onClick={() =>
            cash
              .mutateAsync({ invoice_id: chosen.id, amount: chosen.balance, reference })
              .then((p) => onDone(p))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        >
          {t('counter.take')}
        </Button>
      </div>
      <div className="grid gap-3 border-t border-line pt-4">
        <h3 className="m-0 text-base font-semibold">{t('payOrder.title')}</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('payOrder.orderNo')}
            value={order.order_no}
            onChange={(e) => setOrder({ ...order, order_no: e.target.value })}
          />
          <TextField
            label={t('payOrder.bank')}
            value={order.bank_name}
            onChange={(e) => setOrder({ ...order, bank_name: e.target.value })}
          />
          <TextField
            label={t('payOrder.branch')}
            value={order.bank_branch}
            onChange={(e) => setOrder({ ...order, bank_branch: e.target.value })}
          />
          <TextField
            label={t('payOrder.date')}
            type="date"
            value={order.order_date}
            onChange={(e) => setOrder({ ...order, order_date: e.target.value })}
          />
        </div>
        <div className="grid gap-1">
          <span className="text-sm">{t('payOrder.scan')}</span>
          <FileUpload purpose="EVIDENCE" onUploaded={(f) => setScan(f.id)} />
        </div>
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={
            payOrder.isPending ||
            mayRecord === false ||
            !order.order_no.trim() ||
            !order.bank_name.trim() ||
            !order.bank_branch.trim()
          }
          onClick={() =>
            payOrder
              .mutateAsync({
                ...order,
                invoice_id: chosen.id,
                amount: chosen.balance,
                scan_file_id: scan,
              })
              .then((p) => onDone(p))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        >
          {t('payOrder.submit')}
        </Button>
      </div>
      <div className="grid gap-3 border-t border-line pt-4">
        <h3 className="m-0 text-base font-semibold">{t('pay.bank.title')}</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('pay.bank.bank')}
            value={slip.bank_name}
            onChange={(e) => setSlip({ ...slip, bank_name: e.target.value })}
          />
          <TextField
            label={t('pay.bank.branch')}
            value={slip.bank_branch}
            onChange={(e) => setSlip({ ...slip, bank_branch: e.target.value })}
          />
          <TextField
            label={t('pay.bank.slipNo')}
            value={slip.slip_no}
            onChange={(e) => setSlip({ ...slip, slip_no: e.target.value })}
          />
          <TextField
            label={t('pay.bank.date')}
            type="date"
            value={slip.slip_date}
            onChange={(e) => setSlip({ ...slip, slip_date: e.target.value })}
          />
        </div>
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={
            bank.isPending || mayRecord === false || !slip.bank_name.trim() || !slip.slip_no.trim()
          }
          onClick={() =>
            bank
              .mutateAsync({ ...slip, invoice_id: chosen.id, amount: chosen.balance })
              .then((p) => onDone(p))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        >
          {t('counter.recordSlip')}
        </Button>
      </div>
      {chosen.can_mock_pay ? (
        <div className="grid gap-3 border-t border-line pt-4">
          <h3 className="m-0 text-base font-semibold">{t('counter.mobile')}</h3>
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            disabled={mockPay.isPending || mayRecord === false}
            onClick={() =>
              mockPay
                .mutateAsync(chosen.id)
                .then(() => {
                  toast.success(t('invoice.paid'))
                  onDone(null)
                })
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('counter.mobileTake')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
