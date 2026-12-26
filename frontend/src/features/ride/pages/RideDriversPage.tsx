import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { Button } from '@/shared/components/ui/button'
import { formatDate, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  DRIVER_STATUSES,
  type DriverStatus,
  PAGE_SIZE,
  type RideDriverRow,
  useRideDrivers,
} from '../api/rideApi'

const col = createColumns<RideDriverRow>()

/** The drivers of the ride app by their state; the waiting ones first (RD1.2). */
export default function RideDriversPage() {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const [status, setStatus] = useState<DriverStatus>('PENDING')
  const [page, setPage] = useState(1)
  const q = useRideDrivers(status, page)
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('drivers.name'),
      cell: ({ row }) => (
        <Link to={`/ride/drivers/${row.original.id}`} className="font-semibold">
          {pickLang({ ...row.original }, 'name', lang)}
        </Link>
      ),
    }),
    col.display({
      id: 'licence',
      header: t('drivers.licence'),
      cell: ({ row }) => <span dir="ltr">{row.original.licence_no}</span>,
    }),
    col.display({
      id: 'until',
      header: t('drivers.licenceUntil'),
      cell: ({ row }) =>
        row.original.licence_valid_until ? formatDate(row.original.licence_valid_until, lang) : '—',
    }),
    col.display({
      id: 'mobile',
      header: t('riders.mobile'),
      cell: ({ row }) => <span dir="ltr">{row.original.mobile ?? '—'}</span>,
    }),
    col.display({
      id: 'since',
      header: t('drivers.asked'),
      cell: ({ row }) => formatDate(row.original.created_at, lang),
    }),
  ])
  return (
    <div className="grid gap-4">
      <PageHeader title={t('drivers.title')} subtitle={t('drivers.subtitle')} />
      <div role="group" aria-label={t('tariff.state')} className="flex flex-wrap gap-2">
        {DRIVER_STATUSES.map((s) => (
          <Button
            key={s}
            className="min-h-11"
            variant={s === status ? 'default' : 'outline'}
            aria-pressed={s === status}
            onClick={() => {
              setStatus(s)
              setPage(1)
            }}
          >
            {t(`drivers.states.${s}`)}
          </Button>
        ))}
      </div>
      <DataTable
        columns={columns}
        data={q.data?.results ?? []}
        getRowId={(r) => r.id}
        caption={t('drivers.title')}
        isLoading={q.isPending}
        emptyTitle={t('drivers.none')}
      />
      <Pager total={q.data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} />
    </div>
  )
}
