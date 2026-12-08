import { useTranslation } from 'react-i18next'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { useGarageVerification } from '../api/garageVerificationApi'

/** The NID check, the ticks and the missing papers of a garage and charging point application
 * (X7.1). The officer reads them on the review screen; nothing is masked. */
export function GarageVerificationPanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('garage')
  const lang = useLang()
  const { t: tp } = useTranslation('person')
  const { t: ta } = useTranslation('applications')
  const field = (f: string) => tp(`nidCheck.fields.${f}`, { defaultValue: f })
  const apiError = useApiError()
  const q = useGarageVerification(applicationId)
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
      <p className="m-0 text-sm">
        {t('application.wantsGarage')}:{' '}
        {q.data.wants.garage ? t('application.yes') : t('application.no')} ·{' '}
        {t('application.wantsCharging')}:{' '}
        {q.data.wants.charging ? t('application.yes') : t('application.no')}
      </p>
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
