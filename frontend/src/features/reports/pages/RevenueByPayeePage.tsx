import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { getPayeeRevenueReport } from '../api/reportsApi'

const PERIODS = ['today', '7d', '30d', 'month', 'fy'] as const

export default function RevenueByPayeePage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const [period, setPeriod] = useState<(typeof PERIODS)[number]>('month')
  const report = useQuery({
    queryKey: ['reports', 'fixed', 'revenue-by-payee', period],
    queryFn: () => getPayeeRevenueReport(period),
  })

  if (report.isLoading) return <LoadingState />
  if (report.isError || !report.data) {
    return (
      <ErrorState
        message={report.error ? apiError(report.error) : t('reports.loadFailed')}
        onRetry={() => void report.refetch()}
      />
    )
  }

  // the server names the codes (B-054)
  const labels = report.data.value_labels
  const word = (code: string) => labels?.[code]?.[lang === 'bn' ? 0 : 1] ?? code

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={t('reports.payeeRevenue')} />
        <Button variant="outline" className="min-h-11" onClick={() => navigate('/reports')}>
          {t('reports.back')}
        </Button>
      </div>
      <label className="grid max-w-sm gap-1 text-sm">
        {t('reports.period')}
        <select
          className="min-h-11 rounded-md border border-line bg-canvas px-3"
          value={period}
          onChange={(event) => setPeriod(event.target.value as (typeof PERIODS)[number])}
        >
          {PERIODS.map((value) => (
            <option key={value} value={value}>
              {t(`reports.periodOptions.${value}`)}
            </option>
          ))}
        </select>
      </label>
      <div className="grid gap-3 sm:grid-cols-3">
        {(['gross', 'refunded', 'net'] as const).map((key) => (
          <div key={key} className="rounded-xl border border-line bg-surface p-3">
            <div className="text-xs text-muted">{t(`reports.${key}`)}</div>
            <strong>{formatMoney(report.data.totals[key], lang)}</strong>
          </div>
        ))}
      </div>
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-surface text-start">
              <th scope="col" className="p-2 text-start">
                {t('reports.payee')}
              </th>
              <th scope="col" className="p-2 text-start">
                {t('reports.channel')}
              </th>
              <th scope="col" className="p-2 text-end">
                {t('reports.gross')}
              </th>
              <th scope="col" className="p-2 text-end">
                {t('reports.refunded')}
              </th>
              <th scope="col" className="p-2 text-end">
                {t('reports.net')}
              </th>
            </tr>
          </thead>
          <tbody>
            {report.data.rows.map((row) => (
              <tr key={`${row.payee}-${row.channel}`} className="border-t border-line">
                <td className="p-2">{word(row.payee)}</td>
                <td className="p-2">{word(row.channel)}</td>
                <td className="p-2 text-end">{formatMoney(row.gross, lang)}</td>
                <td className="p-2 text-end">{formatMoney(row.refunded, lang)}</td>
                <td className="p-2 text-end">{formatMoney(row.net, lang)}</td>
              </tr>
            ))}
            {report.data.rows.length === 0 ? (
              <tr>
                <td className="p-3 text-muted" colSpan={5}>
                  {t('reports.noRows')}
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}
