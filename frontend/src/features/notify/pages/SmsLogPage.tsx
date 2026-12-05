import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { useApiError } from '@/shared/api/useApiError'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useSmsLog } from '../api/notifyApi'
import { SmsLogFilters } from '../components/SmsLogFilters'
import {
  EMPTY_SMS_LOG_FILTERS,
  SMS_LOG_PAGE_SIZE,
  type SmsLogFilters as SmsLogFilterValues,
  type SmsLogRow,
  type SmsLogStatus,
} from '../types'

const col = createColumns<SmsLogRow>()

/** The colour of a state: green when it went out, red when it did not, grey while it waits. */
function variantOf(status: SmsLogStatus): ChipVariant {
  if (status === 'SENT') return 'good'
  if (status === 'PENDING') return 'neutral'
  if (status === 'FAILED') return 'warning'
  return 'critical'
}

/** The SMS log (X8.2): every text message the system sent or tried to send.
 *
 * The phone is shown **in full** (ADR-X01: no masking on an officer's screen) and the text of a
 * one-time code arrives already hidden as "OTP (hidden)" — the code is never readable here.
 * There is no resend button: the log is a record, not a control.
 */
export default function SmsLogPage() {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const apiError = useApiError()
  const [filters, setFilters] = useState<SmsLogFilterValues>(EMPTY_SMS_LOG_FILTERS)
  const [page, setPage] = useState(1)
  const q = useSmsLog(filters, page)

  const columns = col.columns([
    col.display({
      id: 'created_at',
      header: t('smsLog.columns.date'),
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{formatDateTime(row.original.created_at, lang)}</span>
      ),
    }),
    col.display({
      id: 'event_code',
      header: t('smsLog.columns.event'),
      cell: ({ row }) => <code className="text-[12.5px]">{row.original.event_code || '—'}</code>,
    }),
    col.display({
      id: 'to_number',
      header: t('smsLog.columns.phone'),
      // ADR-X01: the full number, never masked
      cell: ({ row }) => (
        <span className="font-mono text-[12.5px] whitespace-nowrap">{row.original.to_number}</span>
      ),
    }),
    col.display({
      id: 'text',
      header: t('smsLog.columns.text'),
      cell: ({ row }) => (
        <span className="block max-w-[32ch] truncate" title={row.original.text}>
          {row.original.text}
        </span>
      ),
    }),
    col.display({
      id: 'status',
      header: t('smsLog.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={variantOf(row.original.status)}>
          {t(`smsLog.status.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'attempts',
      header: t('smsLog.columns.attempts'),
      cell: ({ row }) => String(row.original.attempts),
    }),
    col.display({
      id: 'provider_response',
      header: t('smsLog.columns.answer'),
      cell: ({ row }) => {
        const answer = row.original.provider_response || row.original.error
        if (!answer) return '—'
        return (
          <span className="block max-w-[28ch] truncate" title={answer}>
            {answer}
          </span>
        )
      },
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader title={t('smsLog.title')} subtitle={t('smsLog.subtitle')} />
      <SmsLogFilters
        value={filters}
        onApply={(next) => {
          setFilters(next)
          setPage(1)
        }}
      />
      {q.isError ? (
        <ErrorState
          title={t('smsLog.error')}
          message={apiError(q.error)}
          onRetry={() => void q.refetch()}
        />
      ) : (
        <DataTable
          caption={t('smsLog.title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => String(r.id)}
          isLoading={q.isPending}
          page={page}
          pageSize={SMS_LOG_PAGE_SIZE}
          total={q.data?.count}
          onPageChange={setPage}
          emptyTitle={t('smsLog.empty')}
        />
      )}
    </div>
  )
}
