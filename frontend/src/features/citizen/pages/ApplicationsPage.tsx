import { useTranslation } from 'react-i18next'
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
    <li className="grid gap-1 rounded-xl border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link to={target} className="min-h-11 content-center font-semibold">
          {a.application_no}
        </Link>
        <StateChip state={a.state} submittedAt={a.submitted_at} />
      </div>
      <p className="m-0 text-sm text-muted">
        {ta(`type.${a.type}`)}
        {a.chassis_no ? ` · ${a.chassis_no}` : ''}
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
    </div>
  )
}
