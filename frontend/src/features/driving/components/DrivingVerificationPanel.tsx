import { useTranslation } from 'react-i18next'
import { formatDate, formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { useDrivingVerification, useLearnerPermit } from '../api/drivingVerificationApi'

/** The NID check and the missing papers of the driving application (X6.1). */
export function DrivingVerificationPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('driving')
  const lang = useLang()
  const { t: tp } = useTranslation('person')
  const { t: ta } = useTranslation('applications')
  const field = (f: string) => tp(`nidCheck.fields.${f}`, { defaultValue: f })
  const apiError = useApiError()
  const q = useDrivingVerification(applicationId)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const check = q.data.nid_check
  const checked = Boolean(check.result)
  return (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="m-0 text-base font-semibold">{t('verification.nidCheck')}</h2>
      <p className="m-0 text-sm">
        {checked
          ? tp(`nidCheck.result.${check.result}`, { defaultValue: check.result })
          : t('verification.nidNotChecked')}
        {check.checked_at ? ` · ${formatDateTime(check.checked_at, lang)}` : ''}
      </p>
      {check.matched.length > 0 ? (
        <p className="m-0 text-sm">
          {t('verification.nidMatched')}: {check.matched.map(field).join(', ')}
        </p>
      ) : null}
      {check.mismatched.length > 0 ? (
        <p className="m-0 text-sm text-bad">
          {t('verification.nidMismatched')}: {check.mismatched.map(field).join(', ')}
        </p>
      ) : null}
      {q.data.missing_documents.length > 0 ? (
        <p className="m-0 text-sm text-warn">
          {t('verification.missing')}:{' '}
          {q.data.missing_documents.map((key) => t(`document.${key}`)).join(', ')}
        </p>
      ) : null}
      {q.data.flags.length > 0 ? (
        <p className="m-0 text-sm text-warn">
          {t('verification.flags')}:{' '}
          {q.data.flags.map((f) => ta(`flag.${f}`, { defaultValue: f })).join(', ')}
        </p>
      ) : null}
    </section>
  )
}

/** The learner permit of an issued application (X6.1): the number, the validity and the PDF. */
export function LearnerPermitPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('driving')
  const lang = useLang()
  const q = useLearnerPermit(applicationId)
  if (q.isError) return null
  if (q.isLoading || !q.data) return null
  const permit = q.data
  return (
    <section className="grid gap-2 rounded-xl border border-good bg-good/10 p-4">
      <h2 className="m-0 text-base font-semibold">{t('verification.permit')}</h2>
      <p className="m-0">
        <span className="font-mono">{permit.licence_no}</span> ·{' '}
        {formatDate(permit.valid_until, lang)}
      </p>
      {permit.pdf_url ? (
        <Button asChild className="min-h-11 justify-self-start">
          <a href={permit.pdf_url} target="_blank" rel="noopener noreferrer">
            {t('verification.downloadPermit')}
          </a>
        </Button>
      ) : null}
    </section>
  )
}
