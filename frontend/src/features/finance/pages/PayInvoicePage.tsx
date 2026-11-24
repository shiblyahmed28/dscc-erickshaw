import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { Field, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCitizenDues } from '../api/financeApi'
import {
  type PayChannel,
  useCitizenBankDeposit,
  usePayChannels,
  useStartPayment,
} from '../api/paymentApi'

const ALL: PayChannel[] = ['BKASH', 'NAGAD', 'ROCKET', 'SSLCOMMERZ']

/** Citizen Pay page: one card per enabled channel (mock mode: all of them) and a bank deposit slip. */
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
    slip_date: new Date().toISOString().slice(0, 10),
  })
  const [sent, setSent] = useState(false)
  if (dues.isLoading || channels.isLoading) return <LoadingState />
  if (dues.isError || !dues.data || channels.isError || !channels.data)
    return <ErrorState message={apiError(dues.error ?? channels.error)} />
  const invoice = dues.data.items.find((i) => i.id === invoiceId)
  if (!invoice) return <ErrorState message={t('pay.notPayable')} />
  const enabled = ALL.filter((c) => channels.data.online.includes(c))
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
      <p className="m-0 text-3xl font-semibold" aria-label={t('pay.amount')}>
        {formatMoney(invoice.balance, lang)}
      </p>
      {channels.data.mock ? (
        <p className="m-0 rounded-xl border border-warn bg-warn/10 p-3 text-sm">
          {t('citizen.mock')}
        </p>
      ) : null}
      {enabled.length === 0 ? <p className="m-0 text-sm">{t('pay.noChannel')}</p> : null}
      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2" aria-label={t('pay.channels')}>
        {enabled.map((c) => (
          <li key={c}>
            <Button
              variant="outline"
              className="min-h-14 w-full justify-start text-base"
              disabled={start.isPending}
              onClick={() => void go(c)}
            >
              {t(`pay.channel.${c}`)}
            </Button>
          </li>
        ))}
      </ul>
      {channels.data.bank_deposit ? (
        <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
          <h3 className="m-0 text-base font-semibold">{t('pay.bank.title')}</h3>
          <p className="m-0 text-sm text-muted">{t('pay.bank.hint')}</p>
          {sent ? (
            <p role="status" className="m-0 text-sm text-ok">
              {t('pay.bank.sent')}
            </p>
          ) : (
            <>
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
            </>
          )}
        </section>
      ) : null}
      <Link to="/dues" className="text-sm underline">
        {t('pay.back')}
      </Link>
    </div>
  )
}
