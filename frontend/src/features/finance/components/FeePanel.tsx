import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useMockPay } from '../api/financeApi'
import { InvoiceChip } from './InvoiceChips'
import type { InvoiceStatus } from '../types'

export interface InspectionFee {
  invoice_id: string
  invoice_no: string
  status: InvoiceStatus
  total: string
  blocks_completion: boolean
}

/** The fitness fee of an inspection: what is owed, whether it blocks completion, a test-pay button
 * (only while the server runs in `PAYMENT_MODE=mock`). */
export function FeePanel({ fee }: { fee: InspectionFee | null }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const pay = useMockPay()
  if (!fee) return null
  return (
    <section
      aria-label={t('fee.title')}
      className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
    >
      <strong className="text-sm">{t('fee.title')}</strong>
      <span className="font-mono text-xs">{fee.invoice_no}</span>
      <span>{formatMoney(fee.total, lang)}</span>
      <InvoiceChip status={fee.status} />
      {fee.blocks_completion ? (
        <span role="status" className="text-sm text-warn">
          {t('fee.blocks')}
        </span>
      ) : null}
      {fee.status === 'UNPAID' ? (
        <Can perm={['payment.record_counter', 'inspection.record']}>
          <Button
            size="sm"
            className="min-h-11"
            disabled={pay.isPending}
            onClick={() =>
              pay
                .mutateAsync(fee.invoice_id)
                .then(() => toast.success(t('invoice.paid')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('invoice.mockPay')}
          </Button>
        </Can>
      ) : null}
    </section>
  )
}
