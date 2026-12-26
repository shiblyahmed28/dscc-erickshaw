import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  PAGE_SIZE,
  type Tariff,
  useCurrentTariff,
  useTariffActions,
  useTariffs,
} from '../api/rideApi'
import { TariffNumbers } from '../components/TariffNumbers'
import { TariffEditor } from '../components/TariffEditor'
import { blankForm, formOf, type TariffForm } from '../tariffForm'

const col = createColumns<Tariff>()
const CHIP = {
  DRAFT: 'warning',
  IN_FORCE: 'good',
  SCHEDULED: 'neutral',
  REPLACED: 'neutral',
  RETIRED: 'neutral',
} as const

interface Editing {
  id: string | null
  title: string
  start: TariffForm
}

/** The versions of the fare table (RD1.1): a draft, a second person's approval, the history. */
export default function TariffPage() {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const q = useTariffs(page)
  const inForce = useCurrentTariff()
  const { approve, retire } = useTariffActions()
  const [editing, setEditing] = useState<Editing | null>(null)
  const [asking, setAsking] = useState<{ what: 'approve' | 'retire'; row: Tariff } | null>(null)

  if (q.isError || inForce.isError)
    return <ErrorState onRetry={() => void Promise.all([q.refetch(), inForce.refetch()])} />
  if (editing)
    return (
      <div className="grid gap-4">
        <PageHeader title={t('tariff.title')} subtitle={t('tariff.subtitle')} />
        <TariffEditor {...editing} onClose={() => setEditing(null)} />
      </div>
    )

  const no = (row: Tariff) => t('tariff.version', { no: formatNumber(row.version_no, lang) })
  const rows = q.data?.results ?? []
  const current = inForce.data
  const startNew = () =>
    setEditing({
      id: null,
      title: t('tariff.new'),
      // the numbers in force are the usual starting point
      start: current ? formOf(current, new Date()) : blankForm(new Date()),
    })
  const act = () => {
    if (!asking) return
    const action = asking.what === 'approve' ? approve : retire
    action.mutate(asking.row, {
      onSuccess: () => toast.success(t(`tariff.${asking.what}d`)),
      onError: (error: unknown) => toast.error(apiError(error)),
    })
    setAsking(null)
  }

  const columns = col.columns([
    col.display({
      id: 'version',
      header: t('tariff.versionHead'),
      cell: ({ row }) => no(row.original),
    }),
    col.display({
      id: 'state',
      header: t('tariff.state'),
      cell: ({ row }) => (
        <StatusChip variant={CHIP[row.original.state]}>
          {t(`tariff.states.${row.original.state}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'from',
      header: t('field.effective_from'),
      cell: ({ row }) => formatDateTime(row.original.effective_from, lang),
    }),
    col.display({
      id: 'base',
      header: t('field.base_fare'),
      cell: ({ row }) => formatMoney(row.original.base_fare, lang),
    }),
    col.display({
      id: 'perKm',
      header: t('field.per_km'),
      cell: ({ row }) => formatMoney(row.original.per_km, lang),
    }),
    col.display({
      id: 'people',
      header: t('tariff.people'),
      cell: ({ row }) => (
        <span className="text-sm">
          {t('tariff.writtenBy', { name: row.original.created_by_name || '—' })}
          {row.original.approved_by_name ? (
            <>
              <br />
              {t('tariff.approvedBy', { name: row.original.approved_by_name })}
            </>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => {
        const r = row.original
        const coming = r.state === 'DRAFT' || r.state === 'SCHEDULED'
        return (
          <div className="flex flex-wrap gap-2">
            <Can perm="ride.tariff.edit">
              {r.state === 'DRAFT' ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setEditing({
                      id: r.id,
                      title: t('tariff.edit', { version: no(r) }),
                      start: formOf(r),
                    })
                  }
                >
                  {t('tariff.change')}
                </Button>
              ) : null}
            </Can>
            {r.can_approve ? (
              <Button size="sm" onClick={() => setAsking({ what: 'approve', row: r })}>
                {t('tariff.approve')}
              </Button>
            ) : null}
            {coming ? (
              <Can perm={['ride.tariff.edit', 'ride.tariff.approve']}>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setAsking({ what: 'retire', row: r })}
                >
                  {t('tariff.retire')}
                </Button>
              </Can>
            ) : null}
          </div>
        )
      },
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader title={t('tariff.title')} subtitle={t('tariff.subtitle')} />
      {current === null ? (
        <p role="status" className="m-0 rounded-lg border border-warn bg-warn/10 p-3 text-sm">
          {t('tariff.noneInForce')}
        </p>
      ) : null}
      <Can perm="ride.tariff.edit">
        <div>
          <Button className="min-h-11" disabled={inForce.isPending} onClick={startNew}>
            {t('tariff.new')}
          </Button>
        </div>
      </Can>
      <DataTable
        columns={columns}
        data={rows}
        getRowId={(r) => r.id}
        caption={t('tariff.title')}
        isLoading={q.isPending}
        emptyTitle={t('tariff.none')}
      />
      <Pager total={q.data?.count ?? 0} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} />
      {asking ? (
        <ConfirmDialog
          open
          title={t(`tariff.${asking.what}Title`, { version: no(asking.row) })}
          description={
            asking.what === 'approve'
              ? t('tariff.approveBody', { from: formatDateTime(asking.row.effective_from, lang) })
              : t('tariff.retireBody')
          }
          confirmLabel={t(`tariff.${asking.what}`)}
          destructive={asking.what === 'retire'}
          onConfirm={act}
          onCancel={() => setAsking(null)}
        >
          {asking.what === 'approve' ? <TariffNumbers tariff={asking.row} /> : null}
        </ConfirmDialog>
      ) : null}
    </div>
  )
}
