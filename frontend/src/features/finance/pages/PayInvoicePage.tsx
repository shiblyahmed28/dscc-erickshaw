import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { Field, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayInDhaka } from '@/shared/i18n/today'
import { useCitizenDues } from '../api/financeApi'
import {
  type ChannelButton,
  type PayChannel,
  useCitizenBankDeposit,
  usePayChannels,
  useStartPayment,
} from '../api/paymentApi'

/** Two letters a reader would call two letters: cutting code units broke conjuncts (ব্র → ব্). */
function initials(text: string): string {
  const letters = [...new Intl.Segmenter('bn', { granularity: 'grapheme' }).segment(text)]
  const first = letters[0]?.segment ?? ''
  return first.length > 1 ? first : first + (letters[1]?.segment ?? '')
}

/**
 * Citizen Pay page (W3.1): who gets the money, the amount broken down, one button per channel (the
 * online ones open the hosted checkout; the counter and the pay order are recorded by an operator
 * of the payee) and the bank deposit slip.
 */
export default function PayInvoicePage() {
  const { invoiceId = '' } = useParams()
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const dues = useCitizenDues()
  const channels = usePayChannels()
  const start = useStartPayment(invoiceId)
  const bank = useCitizenBankDeposit(invoiceId)
  const [slip, setSlip] = useState({
    bank_name: '',
    bank_branch: '',
    slip_no: '',
    slip_date: todayInDhaka(),
  })
  const [sent, setSent] = useState(false)
  const [info, setInfo] = useState<ChannelButton | null>(null)
  if (dues.isLoading || channels.isLoading) return <LoadingState />
  if (dues.isError || !dues.data || channels.isError || !channels.data)
    return <ErrorState message={apiError(dues.error ?? channels.error)} />
  const invoice = dues.data.items.find((i) => i.id === invoiceId)
  if (!invoice) return <ErrorState message={t('pay.notPayable')} />
  const buttons = channels.data.channels
  const name = (x: { name_bn: string; name_en: string }) => (lang === 'bn' ? x.name_bn : x.name_en)
  const go = (channel: PayChannel) =>
    start
      .mutateAsync(channel)
      .then((p) => {
        if (p.redirect_url) window.location.assign(p.redirect_url)
      })
      .catch((e: unknown) => toast.error(apiError(e)))
  return (
    <div className="grid gap-4">
      <h2 className="m-0 text-lg font-semibold">{t('pay.title')}</h2>
      <p className="m-0 text-sm">
        <span className="font-mono">{invoice.invoice_no}</span> · {t(`kind.${invoice.kind}`)}
      </p>
      <p className="m-0 text-sm" data-testid="payee">
        {t('pay.payee')}: <strong>{name(invoice.payee)}</strong>
      </p>
      <section aria-label={t('pay.breakdown.title')} className="rounded-xl border border-line p-3">
        <table className="w-full text-sm">
          <tbody>
            {invoice.lines.map((l, i) => (
              <tr key={`${l.code}-${i}`}>
                <td className="py-0.5">
                  {lang === 'bn' ? l.description_bn : l.description_en}
                  {l.quantity > 1 ? ` × ${formatNumber(l.quantity, lang)}` : ''}
                </td>
                <td className="py-0.5 text-right">
                  {formatMoney((Number(l.unit_amount) * l.quantity).toFixed(2), lang)}
                </td>
              </tr>
            ))}
            <tr>
              <td className="py-0.5 text-muted">{t('pay.breakdown.vat')}</td>
              <td className="py-0.5 text-right">{formatMoney(invoice.vat_total, lang)}</td>
            </tr>
            {Number(invoice.tax_total) > 0 || invoice.show_tax ? (
              <tr>
                <td className="py-0.5 text-muted">{t('pay.breakdown.tax')}</td>
                <td className="py-0.5 text-right">{formatMoney(invoice.tax_total, lang)}</td>
              </tr>
            ) : null}
            {Number(invoice.penalty) > 0 ? (
              <tr>
                <td className="py-0.5 text-muted">{t('pay.breakdown.penalty')}</td>
                <td className="py-0.5 text-right">{formatMoney(invoice.penalty, lang)}</td>
              </tr>
            ) : null}
            {Number(invoice.discount) > 0 ? (
              <tr>
                <td className="py-0.5 text-muted">{t('pay.breakdown.discount')}</td>
                <td className="py-0.5 text-right">−{formatMoney(invoice.discount, lang)}</td>
              </tr>
            ) : null}
            {Number(invoice.paid_total) > 0 ? (
              <tr>
                <td className="py-0.5 text-muted">{t('pay.breakdown.paid')}</td>
                <td className="py-0.5 text-right">−{formatMoney(invoice.paid_total, lang)}</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </section>
      <p className="m-0 text-3xl font-semibold" aria-label={t('pay.amount')}>
        {formatMoney(invoice.balance, lang)}
      </p>
      {invoice.payment_pending ? (
        <p role="status" className="m-0 rounded-xl border border-warn bg-surface p-4 text-sm">
          {t('pay.onlineWaiting')}
        </p>
      ) : null}
      {sent || invoice.slip_pending ? (
        <p role="status" className="m-0 rounded-xl border border-good bg-surface p-4 text-sm">
          {t('pay.bank.waiting')}
        </p>
      ) : (
        <>
          {channels.data.mock ? (
            <p className="m-0 rounded-xl border border-warn bg-warn/10 p-3 text-sm">
              {t('citizen.mock')}
            </p>
          ) : null}
          {buttons.length === 0 ? <p className="m-0 text-sm">{t('pay.noChannel')}</p> : null}
          <ul
            className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2"
            aria-label={t('pay.channels')}
          >
            {buttons.map((c) => (
              <li key={c.code}>
                <Button
                  variant="outline"
                  data-logo={c.logo}
                  aria-pressed={info?.code === c.code}
                  className="min-h-14 w-full justify-start gap-3 text-base"
                  disabled={start.isPending}
                  onClick={() => (c.mode === 'CHECKOUT' ? void go(c.code) : setInfo(c))}
                >
                  <span
                    aria-hidden
                    className="grid size-9 flex-none place-items-center rounded-lg bg-soft text-sm font-bold"
                  >
                    {initials(name(c))}
                  </span>
                  {name(c)}
                </Button>
              </li>
            ))}
          </ul>
          {info ? (
            <p role="status" className="m-0 rounded-xl border border-line bg-soft p-3 text-sm">
              {t(info.mode === 'COUNTER' ? 'pay.mode.counter' : 'pay.mode.payOrder', {
                payee: name(invoice.payee),
                invoice: invoice.invoice_no,
              })}
            </p>
          ) : null}
          {channels.data.bank_deposit ? (
            <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
              <h3 className="m-0 text-base font-semibold">{t('pay.bank.title')}</h3>
              <p className="m-0 text-sm text-muted">
                {t('pay.bank.hint', { payee: name(invoice.payee) })}
              </p>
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
                <Field label={t('pay.bank.date')}>
                  {(id) => (
                    <input
                      id={id}
                      type="date"
                      className="min-h-11 rounded-xl border border-line bg-surface px-3"
                      value={slip.slip_date}
                      onChange={(e) => setSlip({ ...slip, slip_date: e.target.value })}
                    />
                  )}
                </Field>
              </div>
              <Button
                className="min-h-11 justify-self-start"
                disabled={bank.isPending || !slip.bank_name.trim() || !slip.slip_no.trim()}
                onClick={() =>
                  bank
                    .mutateAsync({ ...slip, amount: invoice.balance })
                    .then(() => setSent(true))
                    .catch((e: unknown) => toast.error(apiError(e)))
                }
              >
                {t('pay.bank.submit')}
              </Button>
            </section>
          ) : null}
        </>
      )}
      <Link to="/dues" className="text-sm underline">
        {t('pay.back')}
      </Link>
    </div>
  )
}
