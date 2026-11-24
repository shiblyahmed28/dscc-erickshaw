import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { citizenReceipt, useMyPayments } from '../api/paymentApi'
import { PaymentChip } from '../components/PaymentChips'

/** The citizen's own payments, with their receipts. */
export default function MyPaymentsPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const q = useMyPayments()
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  return (
    <div className="grid gap-4">
      <h2 className="m-0 text-lg font-semibold">{t('pay.myPayments')}</h2>
      {q.data.length === 0 ? (
        <EmptyState title={t('pay.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {q.data.map((p) => (
            <li
              key={p.payment_no}
              className="grid gap-2 rounded-xl border border-line bg-surface p-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-sm font-semibold">{p.payment_no}</span>
                <PaymentChip status={p.status} />
                <strong className="ms-auto">{formatMoney(p.amount, lang)}</strong>
              </div>
              <p className="m-0 text-sm">
                {p.invoice_no} · {t(`pay.channel.${p.channel}`, p.channel)} ·{' '}
                {formatDate(p.paid_at ?? p.created_at, lang)}
              </p>
              {p.receipt_id ? (
                <Button
                  variant="outline"
                  className="min-h-11 justify-self-start"
                  onClick={() =>
                    void citizenReceipt(p.payment_no).catch((e: unknown) =>
                      toast.error(apiError(e)),
                    )
                  }
                >
                  {t('pay.receipt')}
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
