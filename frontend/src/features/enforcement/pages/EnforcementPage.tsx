import { useState } from 'react'
import { FileCaseButton } from '@/features/enforcement/components/FileCaseButton'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDateTime, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCases } from '../api/enforcementApi'
import { CASE_STATUS_VARIANT } from '../status'

/** Enforcement cases (Rule 19): filed by police, fines payable to the treasury. */
export default function EnforcementPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const { data, isLoading, isError, error, refetch } = useCases(page)

  if (isLoading) return <LoadingState />
  if (isError || !data) {
    return (
      <ErrorState
        message={isError ? apiError(error) : t('enforcement.loadFailed')}
        onRetry={() => void refetch()}
      />
    )
  }

  const rows = data.results
  if (rows.length === 0) {
    return (
      <div className="grid gap-4">
        <PageHeader title={t('enforcement.title')} actions={<FileCaseButton />} />
        <EmptyState title={t('enforcement.noneFound')} />
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={t('enforcement.title')} actions={<FileCaseButton />} />
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="bg-surface text-start">
              <th scope="col" className="p-2">
                {t('enforcement.caseNo')}
              </th>
              <th scope="col" className="p-2">
                {t('enforcement.offence')}
              </th>
              <th scope="col" className="p-2">
                {t('enforcement.subject')}
              </th>
              <th scope="col" className="p-2">
                {t('enforcement.status')}
              </th>
              <th scope="col" className="p-2 text-right">
                {t('enforcement.fine')}
              </th>
              <th scope="col" className="p-2">
                {t('enforcement.filed')}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id} className="border-t border-line hover:bg-soft">
                <td className="p-2 font-mono text-sm">
                  <Link
                    to={`/enforcement/${c.id}`}
                    className="inline-block min-h-11 content-center underline"
                  >
                    {c.case_no}
                  </Link>
                </td>
                <td className="p-2">{lang === 'bn' ? c.offence.title_bn : c.offence.title_en}</td>
                <td className="p-2 text-sm">
                  {t(`enforcement.subjects.${c.subject_type}`)}
                  <span className="block text-xs text-muted">{c.subject_label?.[lang]}</span>
                </td>
                <td className="p-2 text-sm">
                  <StatusChip variant={CASE_STATUS_VARIANT[c.status]}>
                    {t(`enforcement.statuses.${c.status}`)}
                  </StatusChip>
                </td>
                <td className="p-2 text-right text-sm">{formatMoney(c.fine_amount, lang)}</td>
                <td className="p-2 text-sm">
                  {c.filed_at ? formatDateTime(c.filed_at, lang) : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager total={data.count} page={page} onPageChange={setPage} />
    </div>
  )
}
