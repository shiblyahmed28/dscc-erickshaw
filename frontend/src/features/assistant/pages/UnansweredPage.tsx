import { useTranslation } from 'react-i18next'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { KpiTile } from '@/shared/components/KpiTile'
import { PageHeader } from '@/shared/components/PageHeader'
import { useApiError } from '@/shared/api/useApiError'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useUnanswered } from '../api/assistantApi'
import type { UnansweredRow } from '../types'

const col = createColumns<UnansweredRow>()

/**
 * What people asked the help assistant that it could not answer (X10.5), most frequent first, with
 * the totals. The administrators use it to improve the question bank (MANUALS §22). The text of a
 * question that holds a long number or an e-mail address is never kept, so it never shows here.
 */
export default function UnansweredPage() {
  const { t } = useTranslation('assistant')
  const lang = useLang()
  const apiError = useApiError()
  const q = useUnanswered()

  const columns = col.columns([
    col.display({
      id: 'text',
      header: t('admin.columns.question'),
      cell: ({ row }) => <span lang={row.original.lang}>{row.original.text}</span>,
    }),
    col.display({
      id: 'lang',
      header: t('admin.columns.lang'),
      cell: ({ row }) => t(`admin.lang.${row.original.lang === 'bn' ? 'bn' : 'en'}`),
    }),
    col.display({
      id: 'count',
      header: t('admin.columns.count'),
      cell: ({ row }) => formatNumber(row.original.count, lang),
    }),
  ])

  const data = q.data
  return (
    <div className="grid gap-4">
      <PageHeader title={t('admin.title')} subtitle={t('admin.subtitle')} />
      {q.isError ? (
        <ErrorState
          title={t('admin.error')}
          message={apiError(q.error)}
          onRetry={() => void q.refetch()}
        />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <KpiTile label={t('admin.total')} value={formatNumber(data?.total ?? 0, lang)} />
            <KpiTile
              label={t('admin.unanswered')}
              value={formatNumber(data?.unanswered ?? 0, lang)}
            />
            <KpiTile
              label={t('admin.answeredPercent')}
              value={
                data?.answered_percent == null
                  ? '—'
                  : `${formatNumber(data.answered_percent, lang, { decimals: 1 })}%`
              }
            />
          </div>
          <DataTable
            caption={t('admin.title')}
            columns={columns}
            data={data?.questions ?? []}
            getRowId={(r) => `${r.lang}:${r.text}`}
            isLoading={q.isPending}
            emptyTitle={t('admin.empty')}
          />
        </>
      )}
    </div>
  )
}
