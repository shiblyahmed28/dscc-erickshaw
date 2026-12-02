import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { type ChecklistKind, useRuns } from '../api/checklistApi'

/** Filled checklists the officer may open (X3.3). */
export default function ChecklistRunsPage() {
  const { t } = useTranslation('appointments')
  const apiError = useApiError()
  const q = useRuns()
  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const rows = q.data ?? []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('checklist.title')} />
      {rows.length === 0 ? (
        <EmptyState title={t('checklist.none')} />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="bg-surface">
                {(['application', 'kind', 'status', 'result', 'by'] as const).map((c) => (
                  <th key={c} scope="col" className="p-2 text-start">
                    {t(`checklist.col.${c}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-line">
                  <td className="p-2">
                    <Link
                      to={`/checklists/runs/${r.id}`}
                      className="inline-block min-h-11 content-center underline"
                    >
                      {r.application_no}
                    </Link>
                  </td>
                  <td className="p-2">{t(`checklist.kind.${r.kind as ChecklistKind}`)}</td>
                  <td className="p-2">{t(`checklist.status.${r.status ?? 'DRAFT'}`)}</td>
                  <td className="p-2">{r.result ? t(`checklist.result.${r.result}`) : '—'}</td>
                  <td className="p-2">{r.filled_by_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
