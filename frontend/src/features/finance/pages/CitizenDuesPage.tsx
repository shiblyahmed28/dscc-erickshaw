import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { invoicePdf, mushakPdf, useCitizenDues, useMockPay } from '../api/financeApi'
import { InvoiceChip } from '../components/InvoiceChips'

/** Citizen "Pay dues": what is owed, with the invoice PDF and (test mode) a Pay button. */
export default function CitizenDuesPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCitizenDues()
  const pay = useMockPay('citizen')
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const { summary, items } = q.data
  return (
    <div className="grid gap-4">
      <h2 className="m-0 text-lg font-semibold">{t('citizen.title')}</h2>
      <p className="m-0 text-3xl font-semibold" aria-label={t('citizen.total')}>
        {formatMoney(summary.open_total, lang)}
      </p>
      <p className="m-0 rounded-xl border border-warn bg-warn/10 p-3 text-sm">
        {t('citizen.mock')}
      </p>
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
                {inv.can_mock_pay ? (
                  <Button
                    className="min-h-11"
                    disabled={pay.isPending}
                    onClick={() =>
                      pay
                        .mutateAsync(inv.id)
                        .then(() => toast.success(t('invoice.paid')))
                        .catch((e: unknown) => toast.error(apiError(e)))
                    }
                  >
                    {t('invoice.pay')}
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
