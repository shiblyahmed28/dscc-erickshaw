import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import type { CertStatus } from '../types'

const VARIANT: Record<CertStatus, ChipVariant> = {
  VALID: 'good',
  PENDING_COUNTERSIGN: 'warning',
  EXPIRED: 'critical',
  REVOKED: 'critical',
}

export function CertificateChip({ status }: { status: CertStatus }) {
  const { t } = useTranslation('fitness')
  return <StatusChip variant={VARIANT[status]}>{t(`cert.status.${status}`)}</StatusChip>
}

export function ResultChip({ result }: { result: 'PASS' | 'FAIL' | '' }) {
  const { t } = useTranslation('fitness')
  if (!result) return <StatusChip variant="neutral">{t('result.OPEN')}</StatusChip>
  return (
    <StatusChip variant={result === 'PASS' ? 'good' : 'critical'}>
      {t(`result.${result}`)}
    </StatusChip>
  )
}
