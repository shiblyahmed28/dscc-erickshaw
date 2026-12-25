import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useZones } from '@/features/geo/api/geoApi'
import { FilterSentence } from '@/features/nothi/FilterSentence'
import { useUiStyle } from '@/shared/style/context'
import { FacetShell, type FacetGroup } from '@/features/poth/FacetShell'
import { columnChoices, useHiddenColumns } from '@/features/poth/useHiddenColumns'
import { useFacetCounts } from '@/features/poth/useFacetCounts'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Tabs, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { pickLang, toBnDigits, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { EMPTY_FILTERS, PAGE_SIZE, useVehicles, type VehicleFilters } from '../api/vehicleApi'
import type { VehicleRow, VehicleStatus } from '../types'

const VARIANT: Record<VehicleStatus, ChipVariant> = {
  DRAFT: 'neutral',
  REGISTERED: 'good',
  SUSPENDED: 'warning',
  CANCELLED: 'critical',
  END_OF_LIFE: 'critical',
}
const col = createColumns<VehicleRow>()

export default function VehiclesPage() {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const zones = useZones()
  const { style } = useUiStyle()
  const [filters, setFilters] = useState<VehicleFilters>(EMPTY_FILTERS)
  const [draft, setDraft] = useState<VehicleFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const q = useVehicles(filters, page)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const poth = style === 'poth'
  const [hidden, setHidden] = useHiddenColumns('vehicles')
  const zoneList = zones.data ?? []
  const counts = useFacetCounts(
    '/fleet/vehicles/',
    { q: filters.q, status: filters.status, capacity: filters.capacity, zone: filters.zone },
    [
      { key: 'zone', values: zoneList.map((z) => z.id) },
      { key: 'capacity', values: ['2', '4'] },
      { key: 'status', values: ['DRAFT', 'REGISTERED'] },
    ],
    poth,
  )
  const facet = (key: 'zone' | 'capacity' | 'status', value: string) => {
    setFilters((f) => ({ ...f, [key]: value }) as VehicleFilters)
    setDraft((d) => ({ ...d, [key]: value }) as VehicleFilters)
    setPage(1)
  }
  const groups: FacetGroup[] = [
    {
      key: 'zone',
      label: t('vehicles.zone'),
      value: filters.zone,
      onChange: (value) => facet('zone', value),
      options: zoneList.map((z) => ({
        value: z.id,
        label: `${z.code} · ${pickLang(z as unknown as Record<string, unknown>, 'name', lang)}`,
        count: counts[`zone:${z.id}`],
      })),
    },
    {
      key: 'capacity',
      label: t('vehicles.capacity'),
      value: filters.capacity,
      onChange: (value) => facet('capacity', value),
      options: ['2', '4'].map((c) => ({
        value: c,
        label: digits(c),
        count: counts[`capacity:${c}`],
      })),
    },
    {
      key: 'status',
      label: t('vehicles.columns.status'),
      value: filters.status,
      onChange: (value) => facet('status', value),
      options: (['DRAFT', 'REGISTERED'] as const).map((s) => ({
        value: s,
        label: t(`vehicles.status.${s}`),
        count: counts[`status:${s}`],
      })),
    },
  ]

  const apply = (e: FormEvent) => {
    e.preventDefault()
    setFilters(draft)
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'chassis',
      header: t('vehicles.columns.chassis'),
      cell: ({ row }) => (
        <Link to={`/vehicles/${row.original.id}`} dir="ltr" className="font-mono font-semibold">
          {row.original.chassis_no}
        </Link>
      ),
    }),
    col.display({
      id: 'motor',
      header: t('vehicles.columns.motor'),
      cell: ({ row }) => (
        <span dir="ltr" className="font-mono">
          {row.original.motor_no}
        </span>
      ),
    }),
    col.display({
      id: 'model',
      header: t('vehicles.columns.model'),
      cell: ({ row }) => row.original.model_name || row.original.manufacturer_name_text || '—',
    }),
    col.display({
      id: 'capacity',
      header: t('vehicles.columns.capacity'),
      cell: ({ row }) => digits(row.original.passenger_capacity),
    }),
    col.display({
      id: 'zone',
      header: t('vehicles.columns.zone'),
      cell: ({ row }) =>
        row.original.op_zone_code ? (
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden
              className="size-3.5 rounded-full border border-line"
              style={{ backgroundColor: row.original.colour_hex ?? 'transparent' }}
            />
            {formatZone(row.original.op_zone_code, lang)}
          </span>
        ) : (
          <span className="text-muted">{t('vehicles.noZone')}</span>
        ),
    }),
    col.display({
      id: 'owner',
      header: t('vehicles.columns.owner'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'owner_name', lang) || '—',
    }),
    col.display({
      id: 'status',
      header: t('vehicles.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={VARIANT[row.original.status]}>
          {t(`vehicles.status.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    // X7.2: the vehicles of a garage whose licence has ended are flagged on the officer lists
    col.display({
      id: 'garageLicence',
      header: t('vehicles.columns.garageLicence'),
      cell: ({ row }) =>
        row.original.garage_licence_expired ? (
          <StatusChip variant="critical">{t('vehicles.garageLicenceExpired')}</StatusChip>
        ) : (
          <span className="text-muted">—</span>
        ),
    }),
  ])

  const setTab = (tab: string) => {
    const status = tab === 'all' ? '' : (tab.toUpperCase() as VehicleFilters['status'])
    setFilters({ ...filters, status })
    setDraft({ ...draft, status })
    setPage(1)
  }

  const table = q.isError ? (
    <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  ) : (
    <DataTable
      hiddenColumns={poth ? hidden : undefined}
      caption={t('vehicles.title')}
      columns={columns}
      data={q.data?.results ?? []}
      getRowId={(r) => r.id}
      isLoading={q.isLoading}
      onRowClick={(r) => void navigate(`/vehicles/${r.id}`)}
      page={page}
      pageSize={PAGE_SIZE}
      total={q.data?.count ?? 0}
      onPageChange={setPage}
    />
  )

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('vehicles.title')}
        subtitle={t('vehicles.subtitle')}
        actions={
          <Can perm="vehicle.manage">
            <Button asChild>
              <Link to="/vehicles/new">{t('vehicles.add')}</Link>
            </Button>
          </Can>
        }
      />
      <Tabs
        value={filters.status === '' ? 'all' : filters.status.toLowerCase()}
        onValueChange={setTab}
      >
        <TabsList>
          <TabsTrigger value="all">{t('vehicles.tabs.all')}</TabsTrigger>
          <TabsTrigger value="draft">
            {t('vehicles.tabs.draft')}
            {poth && counts['status:DRAFT'] !== undefined
              ? ` (${digits(counts['status:DRAFT'])})`
              : ''}
          </TabsTrigger>
          <TabsTrigger value="registered">
            {t('vehicles.tabs.registered')}
            {poth && counts['status:REGISTERED'] !== undefined
              ? ` (${digits(counts['status:REGISTERED'])})`
              : ''}
          </TabsTrigger>
        </TabsList>
      </Tabs>
      {poth ? (
        <form
          onSubmit={apply}
          className="flex flex-wrap items-center gap-2"
          data-slot="register-search"
        >
          <input
            type="search"
            aria-label={t('vehicles.search')}
            placeholder={t('vehicles.search')}
            value={draft.q}
            autoComplete="off"
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
            className="min-h-11 min-w-0 flex-1 rounded-[var(--radius)] border border-line-strong bg-surface px-3"
          />
          <Button type="submit">{t('vehicles.searchButton')}</Button>
        </form>
      ) : style === 'nothi' ? (
        <FilterSentence
          lead={t('vehicles.sentence.lead')}
          applyLabel={t('vehicles.searchButton')}
          onApply={apply}
          fields={[
            {
              kind: 'select',
              key: 'zone',
              label: t('vehicles.sentence.zone'),
              value: draft.zone,
              onChange: (zone) => setDraft({ ...draft, zone }),
              any: t('vehicles.allZones'),
              options: (zones.data ?? []).map((z) => ({
                value: z.id,
                label: `${z.code} · ${pickLang(z as unknown as Record<string, unknown>, 'name', lang)}`,
              })),
            },
            {
              kind: 'select',
              key: 'capacity',
              label: t('vehicles.sentence.capacity'),
              value: draft.capacity,
              onChange: (capacity) =>
                setDraft({ ...draft, capacity: capacity as VehicleFilters['capacity'] }),
              any: t('vehicles.anyCapacity'),
              options: [
                { value: '2', label: digits(2) },
                { value: '4', label: digits(4) },
              ],
            },
            {
              kind: 'text',
              key: 'q',
              label: t('vehicles.sentence.q'),
              value: draft.q,
              onChange: (q) => setDraft({ ...draft, q }),
            },
          ]}
        />
      ) : (
        <form
          onSubmit={apply}
          className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[2fr_1fr_1fr_auto]"
        >
          <TextField
            label={t('vehicles.search')}
            value={draft.q}
            autoComplete="off"
            onChange={(e) => setDraft({ ...draft, q: e.target.value })}
          />
          <Field label={t('vehicles.zone')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={draft.zone}
                onChange={(e) => setDraft({ ...draft, zone: e.target.value })}
              >
                <option value="">{t('vehicles.allZones')}</option>
                {(zones.data ?? []).map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('vehicles.capacity')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={draft.capacity}
                onChange={(e) =>
                  setDraft({ ...draft, capacity: e.target.value as VehicleFilters['capacity'] })
                }
              >
                <option value="">{t('vehicles.anyCapacity')}</option>
                <option value="2">{digits(2)}</option>
                <option value="4">{digits(4)}</option>
              </select>
            )}
          </Field>
          <Button type="submit">{t('vehicles.searchButton')}</Button>
        </form>
      )}
      {poth ? (
        <FacetShell
          groups={groups}
          columns={columnChoices(columns)}
          hidden={hidden}
          onHidden={setHidden}
        >
          {table}
        </FacetShell>
      ) : (
        table
      )}
    </div>
  )
}
