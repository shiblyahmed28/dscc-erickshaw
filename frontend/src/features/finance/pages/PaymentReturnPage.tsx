import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { citizenReceipt, OPEN_STATES, usePaymentStatus } from '../api/paymentApi'

/** Where the provider sends the payer back: shows the outcome, polling while it is undecided. */
export default function PaymentReturnPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const [params] = useSearchParams()
  const q = usePaymentStatus(params.get('payment'))
  if (!params.get('payment')) return <p role="alert">{t('pay.return.unknown')}</p>
  if (q.isLoading || !q.data) return <LoadingState />
  const p = q.data
  const open = OPEN_STATES.includes(p.status)
  return (
    <div className="grid gap-4" aria-live="polite">
      <h2 className="m-0 text-lg font-semibold">{t(`pay.return.${p.status}.title`)}</h2>
      <p className="m-0 text-sm">{t(`pay.return.${p.status}.text`)}</p>
      <p className="m-0 text-sm">
        <span className="font-mono">{p.payment_no}</span> · {p.invoice_no} ·{' '}
        <strong>{formatMoney(p.amount, lang)}</strong>
      </p>
      {open ? <p className="m-0 text-sm text-muted">{t('pay.return.waiting')}</p> : null}
      <div className="flex flex-wrap gap-2">
        {p.status === 'SUCCESS' && p.receipt_id ? (
          <Button
            className="min-h-11"
            onClick={() =>
              void citizenReceipt(p.payment_no).catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('pay.receipt')}
          </Button>
        ) : null}
        {p.status === 'FAILED' || p.status === 'CANCELLED' ? (
          <Link to="/dues" className="inline-flex min-h-11 items-center underline">
            {t('pay.tryAgain')}
          </Link>
        ) : null}
        {p.status === 'SUCCESS' ? (
          <Link to="/home" className="inline-flex min-h-11 items-center underline">
            {t('pay.return.next')}
          </Link>
        ) : null}
        <Link to="/payments" className="inline-flex min-h-11 items-center underline">
          {t('pay.myPayments')}
        </Link>
      </div>
    </div>
  )
}
