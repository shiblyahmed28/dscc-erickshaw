import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useApplication } from '../api/applicationApi'
import { FlagChips } from '../components/Messages'

/** After submit: the application number, the decision date, and a print view for the applicant. */
export function SubmittedPage() {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const { id } = useParams()
  const q = useApplication(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={q.isError ? apiError(q.error) : t('detail.notFound')} />
  const app = q.data
  // Rule 4(3): a registration's clock starts with the registration fee, not with the submit
  const registering = app.type === 'NEW' || app.type === 'REGULARISE'
  return (
    <div className="grid max-w-3xl gap-4">
      <PageHeader title={t('done.title')} />
      <section
        aria-label={t('done.title')}
        className="grid gap-2 rounded-xl border border-good bg-good/10 p-5"
      >
        <p className="m-0 text-sm text-muted">{t('done.number')}</p>
        <p className="m-0 text-2xl font-semibold" data-testid="application-no">
          {app.application_no}
        </p>
        {registering ? (
          <p className="m-0">{t('done.dueAfterFee')}</p>
        ) : app.sla_due_on ? (
          <p className="m-0">{t('done.due', { date: formatDate(app.sla_due_on, lang) })}</p>
        ) : null}
        <FlagChips flags={app.flags} />
        <p className="m-0 text-sm text-muted">{t(registering ? 'done.nextFee' : 'done.next')}</p>
      </section>
      <div className="flex flex-wrap gap-2">
        <Button asChild>
          <Link to={`/applications/${app.id}/acknowledgement`}>{t('done.print')}</Link>
        </Button>
        <Button asChild variant="outline">
          <Link to={`/applications/${app.id}`}>{t('done.open')}</Link>
        </Button>
        <Button asChild variant="ghost">
          <Link to="/applications">{t('detail.back')}</Link>
        </Button>
      </div>
      <p className="sr-only">{formatDateTime(app.submitted_at ?? app.created_at, lang)}</p>
    </div>
  )
}

export default SubmittedPage
