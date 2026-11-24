import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useInvoices } from '../api/financeApi'
import { type StaffPayment, staffReceipt, useCounterBank, useCounterCash } from '../api/paymentApi'

/** Counter payment: find the invoice, then take cash (receipt at once) or record a bank slip. */
export default function CounterPaymentPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const [search, setSearch] = useState('')
  const [chosen, setChosen] = useState<{ id: string; invoice_no: string; balance: string } | null>(
    null,
  )
  const [reference, setReference] = useState('')
  const [slip, setSlip] = useState({
    bank_name: '',
    bank_branch: '',
    slip_no: '',
    slip_date: new Date().toISOString().slice(0, 10),
  })
  const [done, setDone] = useState<StaffPayment | null>(null)
  const found = useInvoices({ search, status: 'UNPAID', kind: '', page: 1 })
  const cash = useCounterCash()
  const bank = useCounterBank()
  const list = search.trim().length >= 3 ? (found.data?.results ?? []) : []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('counter.title')} subtitle={t('counter.subtitle')} />
      <TextField
        label={t('counter.find')}
        value={search}
        onChange={(e) => {
          setSearch(e.target.value)
          setChosen(null)
          setDone(null)
        }}
      />
      {!chosen && list.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('counter.results')}>
          {list.map((inv) => (
            <li key={inv.id}>
              <Button
                variant="outline"
                className="min-h-12 w-full justify-between"
                onClick={() =>
                  setChosen({ id: inv.id, invoice_no: inv.invoice_no, balance: inv.balance })
                }
              >
                <span className="font-mono">{inv.invoice_no}</span>
                <span>{formatMoney(inv.balance, lang)}</span>
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {chosen && !done ? (
        <section className="grid gap-4 rounded-2xl border border-line bg-surface p-4">
          <p className="m-0 text-lg font-semibold">
            {chosen.invoice_no} · {formatMoney(chosen.balance, lang)}
          </p>
          <div className="grid gap-3">
            <h3 className="m-0 text-base font-semibold">{t('counter.cash')}</h3>
            <TextField
              label={t('counter.reference')}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
            <Button
              className="min-h-11 justify-self-start"
              disabled={cash.isPending}
              onClick={() =>
                cash
                  .mutateAsync({ invoice_id: chosen.id, amount: chosen.balance, reference })
                  .then((p) => setDone(p))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('counter.take')}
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
              disabled={bank.isPending || !slip.bank_name.trim() || !slip.slip_no.trim()}
              onClick={() =>
                bank
                  .mutateAsync({ ...slip, invoice_id: chosen.id, amount: chosen.balance })
                  .then((p) => setDone(p))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('counter.recordSlip')}
            </Button>
          </div>
        </section>
      ) : null}
      {done ? (
        <section className="grid gap-3 rounded-2xl border border-ok bg-surface p-4" role="status">
          <p className="m-0 font-semibold">
            {done.status === 'SUCCESS' ? t('counter.paid') : t('counter.slipWaiting')}
          </p>
          <p className="m-0 text-sm">
            {done.payment_no} · {formatMoney(done.amount, lang)}
          </p>
          {done.receipt ? (
            <Button
              className="min-h-11 justify-self-start"
              onClick={() =>
                void staffReceipt(done.receipt?.id ?? '').catch((e: unknown) =>
                  toast.error(apiError(e)),
                )
              }
            >
              {t('counter.printReceipt')} {done.receipt.receipt_no}
            </Button>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}
