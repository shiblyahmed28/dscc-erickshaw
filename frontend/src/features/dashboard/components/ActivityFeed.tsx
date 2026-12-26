import { AlertTriangle, Info } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useActivity } from '../api/dashboardApi'

/** Alerts (out-of-zone scans, SLA breaches, NID limit, failures) and recent activity. */
export function ActivityFeed({ query }: { query: string }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const q = useActivity(query)
  const rows = q.data?.results ?? []
  return (
    <section
      aria-label={t('feed.title')}
      className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('feed.title')}</h3>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('feed.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {rows.map((r) => {
            const Icon = r.severity === 'alert' ? AlertTriangle : Info
            const title = lang === 'bn' ? r.title_bn : r.title_en
            return (
              <li key={r.id} className="flex items-start gap-2 text-sm">
                <Icon
                  aria-label={t(r.severity === 'alert' ? 'feed.alert' : 'feed.info')}
                  className={
                    r.severity === 'alert' ? 'mt-0.5 size-4 text-bad' : 'mt-0.5 size-4 text-muted'
                  }
                />
                <div className="grid">
                  {r.link ? (
                    <RecordLink to={r.link} className="min-h-6">
                      {title}
                    </RecordLink>
                  ) : (
                    <span>{title}</span>
                  )}
                  <span className="text-xs text-muted">{formatDateTime(r.at, lang)}</span>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
