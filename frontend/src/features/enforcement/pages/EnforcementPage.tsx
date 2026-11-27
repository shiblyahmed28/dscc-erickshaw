import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatDateTime } from '@/shared/i18n/format'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { apiFetch } from '@/shared/api/client'
import { EmptyState } from '@/shared/components/EmptyState'

type Case = {
  case_no: string
  offence_code: string
  title_en: string
  title_bn: string
  subject_type: string
  status: string
  fine_amount: string | number
  filed_at: string | null
}

type CasePage = {
  results: Case[]
  count: number
}

/** Enforcement cases (Rule 19): filed by police, fines payable to the treasury. */
export default function EnforcementPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['enforcement', 'cases'],
    queryFn: async () => {
      const res = await apiFetch<CasePage | Case[]>('/enforcement/cases/')
      return Array.isArray(res) ? { results: res, count: res.length } : res
    },
  })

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
        <PageHeader title={t('enforcement.title')} />
        <EmptyState title={t('enforcement.noneFound')} />
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={t('enforcement.title')} />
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
              <tr
                key={c.case_no}
                className="border-t border-line hover:bg-soft cursor-pointer"
                onClick={() => navigate(`/enforcement/${c.case_no}`)}
              >
                <td className="p-2 font-mono text-sm">{c.case_no}</td>
                <td className="p-2">{lang === 'bn' ? c.title_bn : c.title_en}</td>
                <td className="p-2 text-sm">{c.subject_type}</td>
                <td className="p-2 text-sm">{c.status}</td>
                <td className="p-2 text-right text-sm">
                  {formatNumber(Number(c.fine_amount), lang)}
                </td>
                <td className="p-2 text-sm">
                  {c.filed_at ? formatDateTime(c.filed_at, lang) : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="m-0 text-sm text-muted">{t('enforcement.count', { n: data.count })}</p>
    </div>
  )
}
