import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { InvoiceChip } from '@/features/finance/components/InvoiceChips'
import { citizenReceipt } from '@/features/finance/api/paymentApi'
import type { InvoiceStatus } from '@/features/finance/types'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type CitizenCase, useCitizenCases } from '../api/citizenCasesApi'
import { CASE_STATUS_VARIANT } from '../status'

function Case({ c }: { c: CitizenCase }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const about = (lang === 'bn' ? c.plate_bn : c.plate_en) || c.licence_no
  const payer = lang === 'bn' ? c.payer_name_bn : c.payer_name_en
  const invoice = c.invoice
  return (
    <li className="grid gap-2 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">{c.case_no}</span>
        <StatusChip variant={CASE_STATUS_VARIANT[c.status]}>
          {t(`cases.status.${c.status}`)}
        </StatusChip>
        <strong className="ms-auto">{formatMoney(c.fine_amount, lang)}</strong>
      </div>
      <p className="m-0 font-semibold">{lang === 'bn' ? c.offence_bn : c.offence_en}</p>
      <p className="m-0 text-sm text-muted">
        {[about, c.place, formatDateTime(c.occurred_at ?? c.filed_at, lang)]
          .filter(Boolean)
          .join(' · ')}
      </p>
      {invoice ? (
        <>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <InvoiceChip status={invoice.status as InvoiceStatus} overdue={invoice.is_overdue} />
            <span>
              {t('cases.due')}: {formatDate(invoice.due_date, lang)}
            </span>
            {invoice.can_pay ? (
              <span className="ms-auto">
                {t('cases.balance')}: <strong>{formatMoney(invoice.balance, lang)}</strong>
              </span>
            ) : null}
          </div>
          <div className="flex flex-wrap gap-2">
            {invoice.can_pay ? (
              <Link
                to={`/dues/${invoice.id}/pay`}
                className="inline-flex min-h-11 items-center rounded-xl bg-primary px-4 font-medium text-primary-foreground"
              >
                {t('cases.pay')}
              </Link>
            ) : null}
            {c.receipts.map((r) => (
              <Button
                key={r.payment_no}
                variant="outline"
                className="min-h-11"
                onClick={() =>
                  void citizenReceipt(r.payment_no).catch((e: unknown) => toast.error(apiError(e)))
                }
              >
                {t('cases.receipt', { no: r.receipt_no })}
              </Button>
            ))}
          </div>
        </>
      ) : c.i_pay ? null : (
        <p className="m-0 text-sm">
          {payer ? t('cases.paidBy', { name: payer }) : t('cases.notYours')}
        </p>
      )}
    </li>
  )
}

/** "মামলা ও জরিমানা" (X4.1): the citizen's own cases; the payer pays and gets the receipt here. */
export default function CitizenCasesPage() {
  const { t } = useTranslation('citizen')
  const apiError = useApiError()
  const q = useCitizenCases()
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  return (
    <div className="grid gap-4">
      <h2 className="m-0 text-lg font-semibold">{t('cases.title')}</h2>
      {q.data.length === 0 ? (
        <EmptyState title={t('cases.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('cases.title')}>
          {q.data.map((c) => (
            <Case key={c.case_no} c={c} />
          ))}
        </ul>
      )}
    </div>
  )
}
