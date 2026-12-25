import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAccidents } from '../api/accidentApi'
import { ACCIDENT_STATUS_VARIANT } from '../status'

/** Accident records (Rule 18) the officer may read. */
export default function AccidentsPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const q = useAccidents(page)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const rows = q.data.results
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('enforcement.accident.title')}
        actions={
          <Can perm="accident.record">
            <Button asChild className="min-h-11">
              <Link to="/enforcement/accidents/new">{t('enforcement.accident.record')}</Link>
            </Button>
          </Can>
        }
      />
      {rows.length === 0 ? (
        <EmptyState title={t('enforcement.accident.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('enforcement.accident.title')}>
          {rows.map((a) => (
            <li
              key={a.id}
              className="relative flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3 text-sm hover:bg-soft"
            >
              <Link
                to={`/enforcement/accidents/${a.id}`}
                className="min-h-11 content-center font-mono font-semibold underline after:absolute after:inset-0 after:rounded-xl"
              >
                {a.accident_no}
              </Link>
              <span>{formatDate(a.accident_date, lang)}</span>
              <span>{lang === 'bn' ? a.location_bn : a.location_en}</span>
              <span className="text-muted">
                {a.vehicles
                  .map((v) => v.label[lang] || v.description)
                  .filter(Boolean)
                  .join(', ')}
              </span>
              <span className="ms-auto">
                {t('enforcement.accident.injured', { n: formatNumber(a.injured_count, lang) })}
              </span>
              <StatusChip variant={ACCIDENT_STATUS_VARIANT[a.status]}>
                {t(`enforcement.accident.statuses.${a.status}`)}
              </StatusChip>
            </li>
          ))}
        </ul>
      )}
      {page > 1 || q.data.next ? (
        <div className="flex items-center justify-between gap-2">
          <Button
            variant="outline"
            className="min-h-11"
            disabled={page === 1}
            onClick={() => setPage((n) => n - 1)}
          >
            {t('table.previous')}
          </Button>
          <span className="text-sm text-muted">
            {t('table.total', { count: formatNumber(q.data.count, lang) })}
          </span>
          <Button
            variant="outline"
            className="min-h-11"
            disabled={!q.data.next}
            onClick={() => setPage((n) => n + 1)}
          >
            {t('table.next')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
