import { useTranslation } from 'react-i18next'
import { useMyLicenceApps } from '@/features/licenceApps/api/licenceAppApi'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useMyApplications } from '../api/citizenApi'
import { StateChip } from '../components/StateChip'
import { isEditableDraft } from '../drafts'
import type { CitizenApplicationRow } from '../types'

export function ApplicationCard({ a }: { a: CitizenApplicationRow }) {
  const { t } = useTranslation('citizen')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const target = isEditableDraft(a) ? `/apply/${a.id}` : `/applications/${a.id}`
  return (
    <li className="relative grid gap-1 rounded-xl border border-line bg-surface p-3 hover:bg-soft">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to={target}
          className="min-h-11 content-center font-semibold after:absolute after:inset-0 after:rounded-xl"
        >
          {a.application_no || ta('list.noNumber')}
        </Link>
        <StateChip state={a.state} submittedAt={a.submitted_at} />
      </div>
      <p className="m-0 text-sm text-muted">
        {ta(`type.${a.type}`)}
        {a.chassis_no ? ` · ${a.chassis_no}` : ''}
      </p>
      <p className="m-0 text-sm" data-testid="row-next-step">
        {lang === 'bn' ? a.next_step.text_bn : a.next_step.text_en}
      </p>
      {a.sla_due_on ? (
        <p className="m-0 text-xs text-muted">
          {t('detail.decisionBy', { date: formatDate(a.sla_due_on, lang) })}
        </p>
      ) : null}
    </li>
  )
}

export default function ApplicationsPage() {
  const { t } = useTranslation('citizen')
  const apiError = useApiError()
  const q = useMyApplications()
  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const rows = q.data ?? []
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('applications.title')}
        actions={
          <Button asChild className="min-h-11">
            <Link to="/apply">{t('home.newApplication')}</Link>
          </Button>
        }
      />
      {rows.length === 0 ? (
        <EmptyState title={t('applications.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('applications.title')}>
          {rows.map((a) => (
            <ApplicationCard key={a.id} a={a} />
          ))}
        </ul>
      )}
      <MyLicenceApplications />
    </div>
  )
}

/** X3.2: the citizen's licence applications under the registration ones. */
function MyLicenceApplications() {
  const { t } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const q = useMyLicenceApps()
  const rows = q.data ?? []
  if (rows.length === 0) return null
  return (
    <section className="grid gap-2" aria-labelledby="my-licence-apps">
      <h2 id="my-licence-apps" className="m-0 text-base font-semibold">
        {t('apps.app.list')}
      </h2>
      <ul className="m-0 grid list-none gap-2 p-0">
        {rows.map((a) => (
          <li
            key={a.id}
            className="relative rounded-xl border border-line bg-surface p-3 hover:bg-soft"
          >
            <Link
              to={`/licence-applications/${a.id}`}
              className="inline-block min-h-11 content-center underline after:absolute after:inset-0 after:rounded-xl"
            >
              {ta(`type.${a.type}`)}
              {a.application_no ? ` · ${a.application_no}` : ''}
            </Link>
            <span className="block text-sm text-muted">
              {lang === 'bn' ? a.state_label.bn : a.state_label.en}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
