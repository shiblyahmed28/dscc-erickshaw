import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useInvoiceNidSearch, useInvoices } from '../api/financeApi'
import { type StaffPayment, staffReceipt } from '../api/paymentApi'
import { InvoiceChip } from '../components/InvoiceChips'
import { RecordPaymentForm, type PayableInvoice } from '../components/RecordPaymentForm'
import { looksLikeNid } from '../nid'
import type { Invoice } from '../types'

/** Counter payment (X2.3): find an invoice that is still open (UNPAID or PARTIAL) by invoice
 * number, application number, the payer's name or mobile, or the payer's NID; then take the money. */
export default function CounterPaymentPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const [search, setSearch] = useState('')
  const [chosen, setChosen] = useState<PayableInvoice | null>(null)
  const [payer, setPayer] = useState('') // who is paying, and for which request
  const [done, setDone] = useState<StaffPayment | 'paid' | null>(null)
  const nidSearch = useInvoiceNidSearch()
  const byNid = looksLikeNid(search)
  const found = useInvoices({
    search: byNid ? '' : search.trim(),
    status: 'OPEN',
    kind: '',
    page: 1,
    enabled: !byNid && search.trim().length >= 3,
  })
  const textResults = !byNid && search.trim().length >= 3 ? (found.data?.results ?? []) : []
  const list: Invoice[] = byNid ? (nidSearch.data ?? []) : textResults
  const nameOf = (inv: Invoice) =>
    (lang === 'bn' ? inv.payer?.name_bn : inv.payer?.name_en || inv.payer?.name_bn) ?? ''
  const choose = (inv: Invoice) => {
    setPayer([nameOf(inv), inv.application_no].filter(Boolean).join(' · '))
    setChosen({
      id: inv.id,
      invoice_no: inv.invoice_no,
      balance: inv.balance,
      payee: inv.payee.code,
      can_mock_pay: inv.can_mock_pay,
    })
  }
  return (
    <div className="grid gap-4">
      <PageHeader title={t('counter.title')} subtitle={t('counter.subtitle')} />
      <TextField
        label={t('counter.find')}
        hint={t('counter.findHint')}
        value={search}
        onChange={(e) => {
          setSearch(e.target.value)
          nidSearch.reset()
          setChosen(null)
          setDone(null)
        }}
      />
      {byNid ? (
        <div>
          <Button
            className="min-h-11"
            disabled={nidSearch.isPending}
            onClick={() => nidSearch.mutate(search, { onError: (e) => toast.error(apiError(e)) })}
          >
            {t('counter.searchNid')}
          </Button>
        </div>
      ) : null}
      {!chosen && list.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('counter.results')}>
          {list.map((inv) => (
            <li key={inv.id}>
              <Button
                variant="outline"
                className="min-h-12 w-full flex-wrap justify-between gap-2"
                onClick={() => choose(inv)}
              >
                <span className="font-mono">{inv.invoice_no}</span>
                {inv.application_no ? (
                  <span className="font-mono text-xs">{inv.application_no}</span>
                ) : null}
                <span className="text-sm">{nameOf(inv)}</span>
                <InvoiceChip status={inv.status} />
                <span>{formatMoney(inv.balance, lang)}</span>
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {!chosen &&
      list.length === 0 &&
      ((byNid && nidSearch.isSuccess) || (!byNid && found.isSuccess && textResults.length === 0)) &&
      (byNid || search.trim().length >= 3) ? (
        <p className="m-0 text-sm text-muted">{t('counter.none')}</p>
      ) : null}
      {chosen && !done ? (
        <section className="grid gap-4 rounded-2xl border border-line bg-surface p-4">
          <p className="m-0 text-lg font-semibold">
            {chosen.invoice_no} · {formatMoney(chosen.balance, lang)}
          </p>
          {payer ? (
            <p className="m-0 text-sm" data-testid="counter-payer">
              {payer}
            </p>
          ) : null}
          <RecordPaymentForm invoice={chosen} onDone={(p) => setDone(p ?? 'paid')} />
        </section>
      ) : null}
      {done ? (
        <section className="grid gap-3 rounded-2xl border border-good bg-surface p-4" role="status">
          <p className="m-0 font-semibold">
            {done === 'paid' || done.status === 'SUCCESS'
              ? t('counter.paid')
              : t('counter.slipWaiting')}
          </p>
          {done !== 'paid' ? (
            <p className="m-0 text-sm">
              {done.payment_no} · {formatMoney(done.amount, lang)}
            </p>
          ) : null}
          {done !== 'paid' && done.receipt ? (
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
