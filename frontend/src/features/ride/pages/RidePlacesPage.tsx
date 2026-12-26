import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker, Tooltip } from 'react-leaflet'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatZone, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { RIDE_COLOURS } from '@/shared/map/layerStyle'
import { type RideArea, type RidePlace, useRideAreas, useRidePlaces } from '../api/rideApi'
import { AreaForm } from '../components/AreaForm'
import { AreaShapes } from '../components/AreaShapes'
import { PlaceForm } from '../components/PlaceForm'

const EDIT = 'settings.dscc.ride'
const placeCol = createColumns<RidePlace>()
const areaCol = createColumns<RideArea>()
type Editing = { kind: 'place'; row: RidePlace | null } | { kind: 'area'; row: RideArea | null }

/** The landmarks and the service areas of DSCC Ride (RD1.1): one map, two lists, two forms. */
export default function RidePlacesPage() {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const places = useRidePlaces()
  const areas = useRideAreas()
  const [tab, setTab] = useState('places')
  const [editing, setEditing] = useState<Editing | null>(null)
  if (places.isError || areas.isError)
    return (
      <ErrorState
        onRetry={() => {
          void places.refetch()
          void areas.refetch()
        }}
      />
    )
  const name = (row: RidePlace | RideArea) => pickLang({ ...row }, 'name', lang)
  const chip = (on: boolean, yes: string, no: string) => (
    <StatusChip variant={on ? 'good' : 'neutral'}>{on ? yes : no}</StatusChip>
  )
  const change = (label: string, next: Editing) => (
    <Can perm={EDIT}>
      <Button
        size="sm"
        variant="outline"
        aria-label={t('places.changeOne', { name: label })}
        onClick={() => setEditing(next)}
      >
        {t('tariff.change')}
      </Button>
    </Can>
  )
  const placeColumns = placeCol.columns([
    placeCol.display({
      id: 'name',
      header: t('places.name'),
      cell: ({ row }) => name(row.original),
    }),
    placeCol.display({
      id: 'zone',
      header: t('places.zone'),
      cell: ({ row }) => formatZone(row.original.zone_code, lang) || '—',
    }),
    placeCol.display({
      id: 'active',
      header: t('tariff.state'),
      cell: ({ row }) => chip(row.original.is_active, t('places.shown'), t('places.hidden')),
    }),
    placeCol.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => change(name(row.original), { kind: 'place', row: row.original }),
    }),
  ])
  const areaColumns = areaCol.columns([
    areaCol.display({ id: 'code', header: t('places.code'), cell: ({ row }) => row.original.code }),
    areaCol.display({
      id: 'name',
      header: t('places.name'),
      cell: ({ row }) => name(row.original),
    }),
    areaCol.display({
      id: 'active',
      header: t('tariff.state'),
      cell: ({ row }) => chip(row.original.is_active, t('places.open'), t('places.closed')),
    }),
    areaCol.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => change(name(row.original), { kind: 'area', row: row.original }),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader title={t('places.title')} subtitle={t('places.subtitle')} />
      {editing?.kind === 'place' ? (
        <PlaceForm place={editing.row} onClose={() => setEditing(null)} />
      ) : editing?.kind === 'area' ? (
        <AreaForm area={editing.row} onClose={() => setEditing(null)} />
      ) : (
        <>
          <BaseMap label={t('places.map')}>
            <AreaShapes areas={areas.data ?? []} />
            {(places.data ?? []).map((p) => (
              <CircleMarker
                key={p.id}
                center={[p.lat, p.lng]}
                radius={6}
                pathOptions={{
                  color: RIDE_COLOURS.placeEdge,
                  weight: 2,
                  fillColor: p.is_active ? RIDE_COLOURS.place : RIDE_COLOURS.closedPlace,
                  fillOpacity: 1,
                }}
              >
                <Tooltip>{name(p)}</Tooltip>
              </CircleMarker>
            ))}
          </BaseMap>
          <Tabs value={tab} onValueChange={setTab}>
            <TabsList className="h-auto max-w-full flex-wrap justify-start">
              <TabsTrigger value="places">{t('places.tabPlaces')}</TabsTrigger>
              <TabsTrigger value="areas">{t('places.tabAreas')}</TabsTrigger>
            </TabsList>
            <TabsContent value="places" className="grid gap-3">
              <Can perm={EDIT}>
                <div>
                  <Button
                    className="min-h-11"
                    onClick={() => setEditing({ kind: 'place', row: null })}
                  >
                    {t('places.newPlace')}
                  </Button>
                </div>
              </Can>
              <DataTable
                columns={placeColumns}
                data={places.data ?? []}
                getRowId={(r) => r.id}
                caption={t('places.tabPlaces')}
                isLoading={places.isPending}
                emptyTitle={t('places.nonePlaces')}
              />
            </TabsContent>
            <TabsContent value="areas" className="grid gap-3">
              <Can perm={EDIT}>
                <div>
                  <Button
                    className="min-h-11"
                    onClick={() => setEditing({ kind: 'area', row: null })}
                  >
                    {t('places.newArea')}
                  </Button>
                </div>
              </Can>
              <DataTable
                columns={areaColumns}
                data={areas.data ?? []}
                getRowId={(r) => r.id}
                caption={t('places.tabAreas')}
                isLoading={areas.isPending}
                emptyTitle={t('places.noneAreas')}
              />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}
