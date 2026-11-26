import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useFormsOutsideSystem } from '../api/applicationApi'

const PAGE_SIZE = 25

/** W5.2: paper forms an officer marked paid (sold before the system), with the remark and who
 * marked them. Their fee is not in the system's revenue. */
export default function FormsOutsideSystemPage() {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const q = useFormsOutsideSystem(page)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const pages = Math.max(1, Math.ceil(q.data.count / PAGE_SIZE))
  return (
    <div className="grid gap-4">
      <PageHeader title={t('outside.title')} subtitle={t('outside.subtitle')} />
      {q.data.results.length === 0 ? (
        <EmptyState title={t('outside.empty')} />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full text-start text-sm">
            <thead className="bg-soft">
              <tr>
                {['no', 'buyer', 'mobile', 'remark', 'markedBy', 'markedAt', 'state'].map((c) => (
                  <th key={c} scope="col" className="p-2 text-start font-semibold">
                    {t(`outside.columns.${c}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {q.data.results.map((r) => (
                <tr key={r.application_id} className="border-t border-line">
                  <td className="p-2 font-semibold">
                    <Link to={`/applications/${r.application_id}`}>{r.application_no}</Link>
                  </td>
                  <td className="p-2">
                    {lang === 'bn'
                      ? r.buyer_name_bn || r.buyer_name_en
                      : r.buyer_name_en || r.buyer_name_bn}
                  </td>
                  <td className="p-2">{r.buyer_mobile}</td>
                  <td className="p-2">{r.remark}</td>
                  <td className="p-2">{r.marked_by}</td>
                  <td className="p-2">{formatDateTime(r.marked_at, lang)}</td>
                  <td className="p-2">{t(`state.${r.state}`, { defaultValue: r.state })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {pages > 1 ? (
        <div className="flex items-center gap-2">
          <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            {t('outside.prev')}
          </Button>
          <span className="text-sm">
            {formatNumber(page, lang)} / {formatNumber(pages, lang)}
          </span>
          <Button variant="outline" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            {t('outside.next')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
