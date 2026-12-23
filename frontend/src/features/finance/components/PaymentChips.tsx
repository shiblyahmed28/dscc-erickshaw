import { useTranslation } from 'react-i18next'
import type { PaymentStatus } from '../api/paymentApi'

const TONE: Record<PaymentStatus, string> = {
  INITIATED: 'border-line text-muted',
  PENDING: 'border-warn text-warn',
  SUCCESS: 'border-good text-good',
  FAILED: 'border-bad text-bad',
  CANCELLED: 'border-line text-muted',
  REVERSED: 'border-bad text-bad',
}

export function PaymentChip({ status }: { status: PaymentStatus }) {
  const { t } = useTranslation('finance')
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${TONE[status]}`}>
      {t(`pay.status.${status}`)}
    </span>
  )
}
