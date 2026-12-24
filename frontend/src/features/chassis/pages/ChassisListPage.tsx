import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useManufacturers } from '@/features/vehicles/api/vehicleApi'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  CHASSIS_PAGE_SIZE,
  EMPTY_CHASSIS_FILTERS,
  useChassisFieldsSetting,
  useChassisList,
  useSetChassisFieldsSetting,
  type ChassisFilters,
} from '../api/chassisApi'
import { ChassisFormDialog } from '../components/ChassisFormDialog'
import { ChassisImportDialog } from '../components/ChassisImportDialog'
import { ChassisStatusChip } from '../components/ChassisStatusChip'
import { CHASSIS_STATUSES, type Chassis } from '../types'

const col = createColumns<Chassis>()

/** Settings → Chassis information: what the manufacturers built, searchable by number. */
export default function ChassisListPage() {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  // the manufacturers' list is a settings master: without that right there is no filter to fill
  const mayListMakers = useAccess().has('page.settings')
  const makers = useManufacturers(mayListMakers)
  const [filters, setFilters] = useState<ChassisFilters>(EMPTY_CHASSIS_FILTERS)
  const [draft, setDraft] = useState<ChassisFilters>(EMPTY_CHASSIS_FILTERS)
  const [page, setPage] = useState(1)
  const [adding, setAdding] = useState(false)
  const [importing, setImporting] = useState(false)
  const q = useChassisList(filters, page)
  const setting = useChassisFieldsSetting()
  const setSetting = useSetChassisFieldsSetting()

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'chassis',
      header: t('chassis.chassisNo'),
      cell: ({ row }) => (
        <Link
          to={`/settings/chassis/${row.original.id}`}
          dir="ltr"
          className="font-mono font-semibold"
        >
          {row.original.chassis_no}
        </Link>
      ),
    }),
    col.display({
      id: 'motor',
      header: t('chassis.motorNo'),
      cell: ({ row }) => (
        <span dir="ltr" className="font-mono">
          {row.original.motor_no}
        </span>
      ),
    }),
    col.display({
      id: 'maker',
      header: t('chassis.manufacturer'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'manufacturer_name', lang),
    }),
    col.display({
      id: 'model',
      header: t('chassis.model'),
      cell: ({ row }) => row.original.model || '—',
    }),
    col.display({
      id: 'year',
      header: t('chassis.year'),
      cell: ({ row }) =>
        row.original.manufacture_year
          ? formatNumber(row.original.manufacture_year, lang).replace(/,/g, '')
          : '—',
    }),
    col.display({
      id: 'seats',
      header: t('chassis.seats'),
      cell: ({ row }) => formatNumber(row.original.seat_capacity, lang),
    }),
    col.display({
      id: 'status',
      header: t('chassis.statusLabel'),
      cell: ({ row }) => (
        <ChassisStatusChip status={row.original.status} frozen={row.original.frozen} />
      ),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('chassis.title')}
        subtitle={t('chassis.subtitle')}
        actions={
          <div className="flex flex-wrap gap-2">
            <Can perm="chassis.import">
              <Button variant="outline" onClick={() => setImporting(true)}>
                {t('chassis.import.open')}
              </Button>
            </Can>
            <Can perm="chassis.manage">
              <Button onClick={() => setAdding(true)}>{t('chassis.add')}</Button>
            </Can>
          </div>
        }
      />
      <Can perm="chassis.manage">
        <div className="flex items-start gap-2 rounded-xl border border-line bg-surface p-3 text-sm">
          <input
            id="chassis-editable"
            type="checkbox"
            className="mt-1"
            aria-describedby="chassis-editable-hint"
            checked={setting.data?.fields_editable ?? false}
            disabled={setting.isLoading || setSetting.isPending}
            onChange={(e) =>
              setSetting.mutate(e.target.checked, {
                onError: (err) => toast.error(apiError(err)),
              })
            }
          />
          <div className="grid gap-0.5">
            <label htmlFor="chassis-editable" className="font-semibold">
              {t('chassis.editable.title')}
            </label>
            <span id="chassis-editable-hint" className="text-muted">
              {t('chassis.editable.hint')}
            </span>
          </div>
        </div>
      </Can>
      <form
        onSubmit={apply}
        className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[2fr_1fr_1fr_auto]"
      >
        <TextField
          label={t('chassis.search')}
          value={draft.q}
          autoComplete="off"
          onChange={(e) => setDraft({ ...draft, q: e.target.value })}
        />
        {mayListMakers ? (
          <Field label={t('chassis.manufacturer')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={draft.manufacturer}
                onChange={(e) => setDraft({ ...draft, manufacturer: e.target.value })}
              >
                <option value="">{t('chassis.allMakers')}</option>
                {(makers.data ?? []).map((m) => (
                  <option key={m.id} value={m.id}>
                    {pickLang(m as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        <Field label={t('chassis.statusLabel')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.status}
              onChange={(e) => setDraft({ ...draft, status: e.target.value })}
            >
              <option value="">{t('chassis.anyStatus')}</option>
              {CHASSIS_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`chassis.status.${s}`)}
                </option>
              ))}
              <option value="FROZEN">{t('chassis.status.FROZEN')}</option>
            </select>
          )}
        </Field>
        <Button type="submit">{t('vehicles.searchButton')}</Button>
      </form>
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('chassis.title')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isLoading}
          onRowClick={(r) => void navigate(`/settings/chassis/${r.id}`)}
          page={page}
          pageSize={CHASSIS_PAGE_SIZE}
          total={q.data?.count ?? 0}
          onPageChange={setPage}
          emptyTitle={t('chassis.none')}
        />
      )}
      {adding ? (
        <ChassisFormDialog
          onClose={(saved) => {
            setAdding(false)
            if (saved) void navigate(`/settings/chassis/${saved.id}`)
          }}
        />
      ) : null}
      {importing ? <ChassisImportDialog onClose={() => setImporting(false)} /> : null}
    </div>
  )
}
