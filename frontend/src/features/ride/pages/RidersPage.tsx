import { type FormEvent, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { formatDate, formatDateTime, toAsciiDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PAGE_SIZE, type Rider, type RiderAction, useRiderAction, useRiders } from '../api/rideApi'

const col = createColumns<Rider>()

/** The accounts of the ride app: find one by its mobile, block it, end its sessions (RD1.2). */
export default function RidersPage() {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const [typed, setTyped] = useState('')
  const [blockedOnly, setBlockedOnly] = useState(false)
  const [mobile, setMobile] = useState('')
  const [page, setPage] = useState(1)
  const [asking, setAsking] = useState<{ row: Rider; action: RiderAction } | null>(null)
  const act = useRiderAction()
  const q = useRiders(
    { ...(mobile ? { mobile } : {}), ...(blockedOnly ? { status: 'BLOCKED' } : {}) },
    page,
  )
  const search = (e: FormEvent) => {
    e.preventDefault()
    setMobile(toAsciiDigits(typed.trim()))
    setPage(1)
  }
  const columns = col.columns([
    col.display({
      id: 'mobile',
      header: t('riders.mobile'),
      cell: ({ row }) => <span dir="ltr">{row.original.mobile}</span>,
    }),
    col.display({
      id: 'name',
      header: t('drivers.name'),
      cell: ({ row }) => row.original.name || '—',
    }),
    col.display({
      id: 'state',
      header: t('tariff.state'),
      cell: ({ row }) => (
        <span className="flex flex-wrap items-center gap-2">
          <StatusChip variant={row.original.status === 'BLOCKED' ? 'critical' : 'good'}>
            {t(`riders.states.${row.original.status}`)}
          </StatusChip>
          {row.original.is_driver ? (
            <StatusChip variant="neutral">{t('riders.driver')}</StatusChip>
          ) : null}
          {row.original.status_reason ? (
            <span className="text-sm text-muted">{row.original.status_reason}</span>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'joined',
      header: t('riders.joined'),
      cell: ({ row }) => formatDate(row.original.created_at, lang),
    }),
    col.display({
      id: 'seen',
      header: t('riders.seen'),
      cell: ({ row }) =>
        row.original.last_seen_at ? formatDateTime(row.original.last_seen_at, lang) : '—',
    }),
    col.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => (
        <Can perm="ride.manage_riders">
          <span className="flex flex-wrap gap-2">
            {(row.original.status === 'BLOCKED'
              ? (['unblock'] as const)
              : (['block', 'end-sessions'] as const)
            ).map((action) => (
              <Button
                key={action}
                size="sm"
                variant="outline"
                onClick={() => setAsking({ row: row.original, action })}
              >
                {t(`riders.do.${action}`)}
              </Button>
            ))}
          </span>
        </Can>
      ),
    }),
  ])
  return (
    <div className="grid gap-4">
      <PageHeader title={t('riders.title')} subtitle={t('riders.subtitle')} />
      <form onSubmit={search} className="flex flex-wrap items-end gap-3">
        <div className="grid gap-1.5">
          <Label htmlFor="rider-mobile">{t('riders.mobile')}</Label>
          <Input
            id="rider-mobile"
            inputMode="tel"
            autoComplete="off"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
          />
        </div>
        <Button type="submit" className="min-h-11">
          {t('riders.search')}
        </Button>
        <label className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            checked={blockedOnly}
            onChange={(e) => {
              setBlockedOnly(e.target.checked)
              setPage(1)
            }}
          />
          {t('riders.blockedOnly')}
        </label>
      </form>
      {q.isError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {apiError(q.error)}
        </p>
      ) : (
        <>
          <DataTable
            columns={columns}
            data={q.data?.results ?? []}
            getRowId={(r) => r.id}
            caption={t('riders.title')}
            isLoading={q.isPending}
            emptyTitle={t('riders.none')}
          />
          <Pager
            total={q.data?.count ?? 0}
            page={page}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
          />
        </>
      )}
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          title={`${t(`riders.do.${asking.action}`)}: ${asking.row.name || asking.row.mobile || ''}`}
          description={t(`riders.help.${asking.action}`)}
          confirmLabel={t(`riders.do.${asking.action}`)}
          destructive={asking.action === 'block'}
          onConfirm={(reason) => {
            act.mutate(
              { id: asking.row.id, action: asking.action, reason },
              {
                onSuccess: () => toast.success(t(`riders.done.${asking.action}`)),
                onError: (e: unknown) => toast.error(apiError(e)),
              },
            )
            setAsking(null)
          }}
          onCancel={() => setAsking(null)}
        />
      ) : null}
    </div>
  )
}
