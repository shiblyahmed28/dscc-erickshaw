import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { usePageGuard } from '@/shared/hooks/usePageGuard'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAppeals } from '../api/appealApi'

/** `/appeals`: appeals waiting for a decision, and the decided ones (`appeal.decide`). */
export default function AppealsPage() {
  const { t } = useTranslation('appeals')
  const lang = useLang()
  const apiError = useApiError()
  const [tab, setTab] = useState<'pending' | 'decided'>('pending')
  const [page, setPage] = useState(1)
  const q = useAppeals(tab, page)
  usePageGuard(q.error, page, setPage)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <div role="tablist" aria-label={t('title')} className="flex gap-2">
        {(['pending', 'decided'] as const).map((k) => (
          <button
            key={k}
            role="tab"
            aria-selected={tab === k}
            onClick={() => {
              setTab(k)
              setPage(1)
            }}
            className={`min-h-11 rounded-full border px-4 text-sm ${tab === k ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
          >
            {t(`tab.${k}`)}
          </button>
        ))}
      </div>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t(`empty.${tab}`)} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t(`tab.${tab}`)}>
          {rows.map((a) => (
            <li
              key={a.id}
              className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <Link to={`/appeals/${a.id}`} className="min-h-6 font-semibold">
                {a.appeal_no}
              </Link>
              <span className="text-sm">{a.application_no}</span>
              <span className="text-sm text-muted">
                {lang === 'bn' ? a.owner_name.bn : a.owner_name.en || a.owner_name.bn}
              </span>
              {a.decision ? (
                <StatusChip variant={a.decision === 'UPHELD' ? 'critical' : 'good'}>
                  {t(`decision.${a.decision}`)}
                </StatusChip>
              ) : (
                <StatusChip variant="warning">{t('pending')}</StatusChip>
              )}
              <span className="ms-auto text-xs text-muted">{formatDate(a.filed_on, lang)}</span>
            </li>
          ))}
        </ul>
      )}
      <Pager total={q.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}
