import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useStartLicenceApp } from '@/features/licenceApps/api/licenceAppApi'
import { openLicencePdf, useMyLicences } from '../api/licenceApi'
import { LICENCE_STATUS_VARIANT } from '../status'

/** Citizen portal "আমার লাইসেন্স" (X3.1): only the licences the citizen holds, with the PDF. */
export default function MyLicencesPage() {
  const { t } = useTranslation('licences')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const q = useMyLicences()
  const start = useStartLicenceApp()

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />

  return (
    <div className="grid gap-4">
      <PageHeader title={t('mine.title')} />
      {q.data.length === 0 ? (
        <EmptyState title={t('mine.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {q.data.map((l) => (
            <li key={l.id} className="grid gap-2 rounded-xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{t(`kinds.${l.kind}`)}</span>
                <StatusChip variant={LICENCE_STATUS_VARIANT[l.status]}>
                  {t(`statuses.${l.status}`)}
                </StatusChip>
              </div>
              <span className="font-mono">{l.licence_no}</span>
              <span className="text-sm text-muted">
                {t('field.validUntil')}:{' '}
                {l.valid_until ? formatDate(l.valid_until, lang) : t('field.followsCompany')}
              </span>
              {l.status_reason ? (
                <p className="m-0 text-sm text-warn">
                  {t('mine.reason')}: {l.status_reason}
                </p>
              ) : null}
              <div className="flex flex-wrap items-center gap-2">
                {l.renewal.application_id ? (
                  <Link
                    to={`/licence-applications/${l.renewal.application_id}`}
                    className="min-h-11 content-center"
                  >
                    {t('mine.renewing', { no: l.renewal.application_no })}
                  </Link>
                ) : l.renewal.can_start ? (
                  <Button
                    className="min-h-11"
                    disabled={start.isPending}
                    onClick={() =>
                      start.mutate(
                        { type: 'LICENCE_RENEWAL', renews: l.id },
                        {
                          onSuccess: (app) => void navigate(`/licence-applications/${app.id}`),
                          onError: (e) => toast.error(apiError(e)),
                        },
                      )
                    }
                  >
                    {t('mine.renew')}
                  </Button>
                ) : null}
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() =>
                    void openLicencePdf(`/citizen/licences/${l.id}/pdf/`).catch((e: unknown) =>
                      toast.error(apiError(e)),
                    )
                  }
                >
                  {t('mine.pdf')}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
