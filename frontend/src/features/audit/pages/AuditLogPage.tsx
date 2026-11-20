import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { useApiError } from '@/shared/api/useApiError'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAuditLogs } from '../api/auditApi'
import { AuditDetailSheet } from '../components/AuditDetailSheet'
import { AuditFilters } from '../components/AuditFilters'
import { EMPTY_FILTERS, PAGE_SIZE, type AuditFilterValues, type AuditLogRow } from '../types'

const col = createColumns<AuditLogRow>()

export default function AuditLogPage() {
  const { t } = useTranslation('audit')
  const lang = useLang()
  const apiError = useApiError()
  const [filters, setFilters] = useState<AuditFilterValues>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<number | null>(null)
  const q = useAuditLogs(filters, page)

  const columns = col.columns([
    col.display({
      id: 'at',
      header: t('columns.at'),
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{formatDateTime(row.original.at, lang)}</span>
      ),
    }),
    col.display({
      id: 'actor',
      header: t('columns.actor'),
      cell: ({ row }) => row.original.actor?.email ?? <em className="text-muted">{t('system')}</em>,
    }),
    col.display({
      id: 'action',
      header: t('columns.action'),
      cell: ({ row }) => (
        <StatusChip variant="neutral">{t(`action.${row.original.action}`)}</StatusChip>
      ),
    }),
    col.display({
      id: 'entity',
      header: t('columns.entity'),
      cell: ({ row }) => <code className="text-[12.5px]">{row.original.entity}</code>,
    }),
    col.display({
      id: 'entityId',
      header: t('columns.entityId'),
      cell: ({ row }) => (
        <span
          title={row.original.entity_id}
          className="block max-w-[14ch] truncate font-mono text-[12.5px]"
        >
          {row.original.entity_id}
        </span>
      ),
    }),
    col.display({
      id: 'ip',
      header: t('columns.ip'),
      cell: ({ row }) => row.original.ip ?? '—',
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <AuditFilters
        value={filters}
        onApply={(next) => {
          setFilters(next)
          setPage(1)
        }}
      />
      {q.isError ? (
        <ErrorState
          title={t('error')}
          message={apiError(q.error)}
          onRetry={() => void q.refetch()}
        />
      ) : (
        <DataTable
          caption={t('title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => String(r.id)}
          isLoading={q.isPending}
          onRowClick={(r) => setSelected(r.id)}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count}
          onPageChange={setPage}
          emptyTitle={t('empty')}
        />
      )}
      <AuditDetailSheet id={selected} onClose={() => setSelected(null)} />
    </div>
  )
}
