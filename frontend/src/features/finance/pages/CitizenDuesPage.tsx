import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { invoicePdf, mushakPdf, useCitizenDues } from '../api/financeApi'
import { InvoiceChip } from '../components/InvoiceChips'

/** Citizen "Pay dues": what is owed, with the invoice PDF and (test mode) a Pay button. */
export default function CitizenDuesPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCitizenDues()
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const { summary, items } = q.data
  return (
    <div className="grid gap-4">
      <h2 className="m-0 text-lg font-semibold">{t('citizen.title')}</h2>
      <Link to="/cases" className="min-h-11 content-center justify-self-start underline">
        {t('citizen.cases')}
      </Link>
      <p className="m-0 text-3xl font-semibold" aria-label={t('citizen.total')}>
        {formatMoney(summary.open_total, lang)}
      </p>
      {items.some((i) => i.can_mock_pay) ? (
        <p className="m-0 rounded-xl border border-warn bg-warn/10 p-3 text-sm">
          {t('citizen.mock')}
        </p>
      ) : null}
      {items.length === 0 ? (
        <EmptyState title={t('citizen.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('citizen.title')}>
          {items.map((inv) => (
            <li key={inv.id} className="grid gap-2 rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-sm font-semibold">{inv.invoice_no}</span>
                <InvoiceChip status={inv.status} overdue={inv.is_overdue} />
                <strong className="ms-auto">{formatMoney(inv.balance, lang)}</strong>
              </div>
              <p className="m-0 text-sm">
                {t(`kind.${inv.kind}`)} · {t('invoice.due')}: {formatDate(inv.due_date, lang)}
              </p>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() =>
                    void invoicePdf(inv.id, 'citizen').catch((e: unknown) =>
                      toast.error(apiError(e)),
                    )
                  }
                >
                  {t('invoice.pdf')}
                </Button>
                {inv.mushak_serial ? (
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() =>
                      void mushakPdf(`/citizen/invoices/${inv.id}/mushak/`).catch((e: unknown) =>
                        toast.error(apiError(e)),
                      )
                    }
                  >
                    {t('invoice.mushak')}
                  </Button>
                ) : null}
                {inv.payment_pending ? (
                  <p role="status" className="m-0 content-center text-sm text-warn">
                    {t('pay.onlineWaiting')}
                  </p>
                ) : null}
                {inv.slip_pending ? (
                  <p role="status" className="m-0 content-center text-sm text-good">
                    {t('pay.bank.waiting')}
                  </p>
                ) : inv.status === 'UNPAID' || inv.status === 'PARTIAL' ? (
                  <Link
                    to={`/dues/${inv.id}/pay`}
                    className="inline-flex min-h-11 items-center rounded-xl bg-primary px-4 font-medium text-primary-foreground"
                  >
                    {t('invoice.pay')}
                  </Link>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
