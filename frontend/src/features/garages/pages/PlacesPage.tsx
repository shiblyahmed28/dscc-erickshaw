import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Tabs, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatNumber, pickLang, toBnDigits, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf } from '@/shared/map/geo'
import { usePlaces, usePlacesGeoJson } from '../api/placeApi'
import { PlacesLayer } from '../components/PlacesLayer'
import { KIND_ROUTE, type Place, type PlaceKind, type PlaceStatus } from '../types'

const VARIANT: Record<PlaceStatus, ChipVariant> = {
  PENDING: 'neutral',
  APPROVED: 'good',
  SUSPENDED: 'warning',
  CLOSED: 'critical',
}
const KINDS: PlaceKind[] = ['garage', 'charging_point', 'parking_area']
const col = createColumns<Place>()

/** Garages, charging points and parking areas: a list and a map of the same rows. */
export function PlacesPage({ kind }: { kind: PlaceKind }) {
  const { t } = useTranslation(['fleet', 'licences'])
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const [view, setView] = useState<'list' | 'map'>('list')
  const rows = usePlaces(kind)
  const geo = usePlacesGeoJson(kind)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const base = `/${kind === 'garage' ? 'garages' : KIND_ROUTE[kind]}`

  const columns = col.columns([
    ...(kind === 'garage'
      ? [
          col.display({
            id: 'no',
            header: t('garages.columns.no'),
            cell: ({ row }) => (
              <Link to={`${base}/${row.original.id}/edit`} className="font-semibold">
                <span dir="ltr">{row.original.garage_no ?? ''}</span>
              </Link>
            ),
          }),
        ]
      : []),
    col.display({
      id: 'name',
      header: t('garages.columns.name'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-2">
          {kind === 'garage' ? (
            pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)
          ) : (
            <Link to={`${base}/${row.original.id}/edit`} className="font-semibold">
              {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}
            </Link>
          )}
          {row.original.is_sample ? (
            <StatusChip variant="warning">{t('garages.sample')}</StatusChip>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'ward',
      header: t('garages.columns.ward'),
      cell: ({ row }) => t('garages.ward', { n: formatNumber(row.original.ward_number, lang) }),
    }),
    col.display({
      id: 'zone',
      header: t('garages.columns.zone'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-1.5">
          <span
            aria-hidden
            className="size-3.5 rounded-full border border-line"
            style={{ backgroundColor: row.original.colour_hex }}
          />
          {formatZone(row.original.op_zone_code, lang)}
        </span>
      ),
    }),
    col.display({
      id: 'capacity',
      header: t('garages.columns.capacity'),
      cell: ({ row }) => digits(row.original.capacity),
    }),
    ...(kind === 'garage'
      ? [
          col.display({
            id: 'licence',
            header: t('garages.columns.licence'),
            cell: ({ row }) => (
              <span className="inline-flex items-center gap-2">
                <span className="font-mono text-xs">{row.original.licence_no || '—'}</span>
                {row.original.licence_status &&
                row.original.licence_status !== 'ACTIVE' &&
                row.original.licence_status !== 'NONE' ? (
                  <StatusChip variant="warning">
                    {t(`licences:statuses.${row.original.licence_status}`, {
                      defaultValue: row.original.licence_status,
                    })}
                  </StatusChip>
                ) : null}
              </span>
            ),
          }),
          col.display({
            id: 'charging',
            header: t('garages.columns.charging'),
            cell: ({ row }) => t(row.original.has_charging ? 'garages.yes' : 'garages.no'),
          }),
          col.display({
            id: 'solar',
            header: t('garages.columns.solar'),
            cell: ({ row }) => t(row.original.uses_solar ? 'garages.yes' : 'garages.no'),
          }),
        ]
      : []),
    col.display({
      id: 'status',
      header: t('garages.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={VARIANT[row.original.status]}>
          {t(`garages.status.${row.original.status}`)}
        </StatusChip>
      ),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('garages.title')}
        subtitle={t('garages.subtitle')}
        actions={
          // X7.3: a garage is created only by a licence (REVISION_X §2 item 6), so the garage
          // list has no "add" button; the charging point and the parking area still do.
          kind === 'garage' ? null : (
            <Can perm="garage.manage">
              <Button asChild>
                <Link to={`${base}/new`}>{t('garages.add')}</Link>
              </Button>
            </Can>
          )
        }
      />
      <nav aria-label={t('garages.title')} className="flex flex-wrap gap-2">
        {KINDS.map((k) => (
          <Button key={k} asChild variant={k === kind ? 'default' : 'outline'} size="sm">
            <Link to={`/${KIND_ROUTE[k]}`} aria-current={k === kind ? 'page' : undefined}>
              {t(`garages.kinds.${k}`)}
            </Link>
          </Button>
        ))}
      </nav>
      <Tabs value={view} onValueChange={(v) => setView(v as 'list' | 'map')}>
        <TabsList>
          <TabsTrigger value="list">{t('garages.list')}</TabsTrigger>
          <TabsTrigger value="map">{t('garages.map')}</TabsTrigger>
        </TabsList>
      </Tabs>
      {rows.isError ? (
        <ErrorState message={apiError(rows.error)} onRetry={() => void rows.refetch()} />
      ) : view === 'list' ? (
        <DataTable
          caption={t(`garages.kinds.${kind}`)}
          columns={columns}
          data={rows.data ?? []}
          getRowId={(r) => r.id}
          isLoading={rows.isLoading}
          emptyTitle={t('garages.empty')}
          onRowClick={(r) => void navigate(`${base}/${r.id}/edit`)}
        />
      ) : (
        <BaseMap
          label={t(`garages.kinds.${kind}`)}
          bounds={boundsOf(geo.data)}
          className="h-[480px]"
        >
          {geo.data ? (
            <PlacesLayer
              data={geo.data}
              labelOf={(p) => String(lang === 'bn' ? p.name_bn : p.name_en)}
            />
          ) : null}
        </BaseMap>
      )}
    </div>
  )
}
