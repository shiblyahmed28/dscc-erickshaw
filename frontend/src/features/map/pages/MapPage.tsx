import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useMap } from 'react-leaflet'
import { useZonesGeoJson } from '@/features/geo/api/geoApi'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION } from '@/shared/map/geo'
import { GeoJsonLayer } from '@/shared/map/GeoJsonLayer'
import { ZoneLayer } from '@/shared/map/ZoneLayer'
import { useGeoLayer, useHeat, useMapSummary, useScanPoints } from '../api/mapApi'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { GarageClusterLayer } from '../components/GarageClusterLayer'
import { GarageDrawer } from '../components/GarageDrawer'
import { HeatLayer } from '../components/HeatLayer'
import { MapLabels } from '../components/MapLabels'
import { labelsOf } from '../lib/labels'
import { LayerControl } from '../components/LayerControl'
import { Legend } from '../components/Legend'
import { MapSearch } from '../components/MapSearch'
import { PointsLayer } from '../components/PointsLayer'
import { ScansLayer } from '../components/ScansLayer'
import { WardChoroplethLayer } from '../components/WardChoroplethLayer'
import { ZoneBadgesLayer } from '../components/ZoneBadgesLayer'
import { ViewportTracker } from '../hooks/useViewport'
import { loadLayers, saveLayers } from '../lib/layers'
import type { HeatWindow, LayerKey, Layers, Located, Viewport, WardMetric } from '../types'

function FlyTo({ target }: { target: { lat: number; lon: number; n: number } | null }) {
  const map = useMap()
  useEffect(() => {
    if (target) map.flyTo([target.lat, target.lon], 17)
  }, [map, target])
  return null
}

/** `/map`: the fleet on OpenStreetMap. Layers are switched in the control (remembered in the
 * browser); badges, heat and scans respect the user's scope on the server. */
export default function MapPage() {
  const { t } = useTranslation('map')
  const lang = useLang()
  const apiError = useApiError()
  const [layers, setLayers] = useState<Layers>(loadLayers)
  const [heatWindow, setHeatWindow] = useState<HeatWindow>('observed')
  const [wardMetric, setWardMetric] = useState<WardMetric>('registered')
  const [viewport, setViewport] = useState<Viewport | null>(null)
  const [garage, setGarage] = useState<string | null>(null)
  const [fly, setFly] = useState<{ lat: number; lon: number; n: number } | null>(null)

  const toggle = (key: LayerKey) =>
    setLayers((l) => {
      const next = { ...l, [key]: !l[key] }
      saveLayers(next)
      return next
    })
  const zonesShape = useZonesGeoJson()
  const summary = useMapSummary()
  const wards = useGeoLayer('wards', viewport, layers.wards)
  const adminZones = useGeoLayer('admin-zones', viewport, layers.adminZones)
  const zoom = viewport?.zoom ?? 0
  const areas = useGeoLayer('areas', viewport, layers.areas && zoom >= 15)
  const routes = useGeoLayer('routes', viewport, layers.routes)
  const restricted = useGeoLayer('restricted-roads', viewport, layers.restricted)
  const slow = useGeoLayer('slow-areas', viewport, layers.slow)
  const garages = useGeoLayer('garages', viewport, layers.garages)
  const charging = useGeoLayer('charging-points', viewport, layers.charging)
  const parking = useGeoLayer('parking-areas', viewport, layers.parking)
  const heat = useHeat(heatWindow, viewport, layers.heat)
  const scans = useScanPoints(heatWindow, viewport, layers.scans)

  const zoneData = zonesShape.data ?? EMPTY_COLLECTION
  const bounds = useMemo(() => boundsOf(zoneData), [zoneData])
  const zones = summary.data?.zones ?? []
  const [found, setFound] = useState<string | null>(null)
  const onFound = (l: Located) => {
    if (!l.garage) return
    setFound(l.garage.id)
    setFly({ lat: l.garage.lat, lon: l.garage.lon, n: Date.now() })
    setGarage(l.garage.id)
  }
  if (zonesShape.isError)
    return (
      <ErrorState message={apiError(zonesShape.error)} onRetry={() => void zonesShape.refetch()} />
    )
  return (
    <div className="relative h-[calc(100vh-8rem)] min-h-[460px]" data-testid="map-page">
      <BaseMap bounds={bounds} label={t('title')} className="h-full rounded-xl">
        <ViewportTracker onChange={setViewport} />
        <FlyTo target={fly} />
        {layers.zones ? <ZoneLayer data={zoneData} labels={!layers.badges} /> : null}
        {layers.wards ? (
          <WardChoroplethLayer
            data={wards.data}
            wards={summary.data?.wards ?? []}
            metric={wardMetric}
          />
        ) : null}
        {layers.adminZones && adminZones.data ? (
          <>
            <GeoJsonLayer kind="admin-zones" data={adminZones.data} />
            <MapLabels
              tone="admin"
              items={labelsOf(adminZones.data, (p) => pickLang(p, 'name', lang))}
            />
          </>
        ) : null}
        {layers.wards && zoom >= 13 && wards.data ? (
          <MapLabels
            tone="ward"
            items={labelsOf(wards.data, (p) => String(formatNumber(Number(p.number), lang)))}
          />
        ) : null}
        {layers.areas && zoom >= 15 && areas.data ? (
          <MapLabels tone="area" items={labelsOf(areas.data, (p) => pickLang(p, 'name', lang))} />
        ) : null}
        {layers.routes && routes.data ? <GeoJsonLayer kind="routes" data={routes.data} /> : null}
        {layers.restricted && restricted.data ? (
          <GeoJsonLayer kind="restricted-roads" data={restricted.data} />
        ) : null}
        {layers.slow && slow.data ? <GeoJsonLayer kind="slow-areas" data={slow.data} /> : null}
        {layers.charging ? <PointsLayer data={charging.data} kind="charging" /> : null}
        {layers.parking ? <PointsLayer data={parking.data} kind="parking" /> : null}
        {layers.heat ? <HeatLayer cells={heat.data?.cells} /> : null}
        {layers.scans ? <ScansLayer points={scans.data?.results} /> : null}
        {layers.garages ? (
          <GarageClusterLayer
            data={garages.data}
            lang={lang}
            onSelect={setGarage}
            highlight={found}
          />
        ) : null}
        {layers.badges ? (
          <ZoneBadgesLayer zones={zones} observedHours={summary.data?.windows.observed_hours} />
        ) : null}
      </BaseMap>
      <div className="pointer-events-none absolute inset-0 z-[1000] flex flex-col justify-between p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="pointer-events-auto">
            <LayerControl
              layers={layers}
              onToggle={toggle}
              heatWindow={heatWindow}
              onWindow={setHeatWindow}
              wardMetric={wardMetric}
              onMetric={setWardMetric}
              windows={summary.data?.windows}
            />
          </div>
          <div className="pointer-events-auto">
            <MapSearch
              onFound={onFound}
              onPlace={(p) => setFly({ lat: p.lat, lon: p.lon, n: Date.now() })}
            />
          </div>
        </div>
        <div className="pointer-events-auto self-start">
          <Legend zones={zones} />
        </div>
      </div>
      <GarageDrawer id={garage} onClose={() => setGarage(null)} />
    </div>
  )
}
