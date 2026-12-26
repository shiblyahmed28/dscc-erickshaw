import 'leaflet/dist/leaflet.css'
import type L from 'leaflet'
import { useEffect, type ReactNode } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import { useCity } from '@/shared/city/city'
import { cn } from '@/shared/utils/cn'

export const OSM_TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const ATTRIBUTION = '© OpenStreetMap contributors'

interface Props {
  children?: ReactNode
  /** Fit the view to these bounds whenever they change. */
  bounds?: L.LatLngBounds | null
  className?: string
  /** Accessible name of the map region. */
  label?: string
}

function FitBounds({ bounds }: { bounds: L.LatLngBounds }) {
  const map = useMap()
  useEffect(() => {
    map.fitBounds(bounds, { padding: [16, 16] })
  }, [map, bounds])
  return null
}

/** Leaflet reads `center` only once: move the view when the city's centre arrives later. */
function Recentre({ center, zoom }: { center: [number, number]; zoom: number }) {
  const map = useMap()
  const [lat, lng] = center
  useEffect(() => {
    map.setView([lat, lng], zoom)
  }, [map, lat, lng, zoom])
  return null
}

/**
 * Leaflet map on OpenStreetMap tiles (ADR-012). The tile server comes from `VITE_MAP_TILE_URL`
 * (development uses the public OSM server; production needs its own) and the attribution is
 * always shown.
 */
/** Until the layers tell the map where to look it shows the city's centre (setting `MAP_CENTER_*`). */
export function BaseMap({ children, bounds, className, label }: Props) {
  const city = useCity()
  const tiles = import.meta.env.VITE_MAP_TILE_URL || OSM_TILES
  return (
    <div
      role="region"
      aria-label={label}
      // `isolate`: Leaflet's own layers (z-index up to 1000) stay below the top bar and dialogs (B-162)
      className={cn('isolate h-[360px] overflow-hidden rounded-xl border border-line', className)}
    >
      <MapContainer
        center={[city.map.lat, city.map.lng]}
        zoom={city.map.zoom}
        scrollWheelZoom
        className="size-full"
        attributionControl
      >
        <TileLayer url={tiles} attribution={ATTRIBUTION} />
        {bounds ? (
          <FitBounds bounds={bounds} />
        ) : (
          <Recentre center={[city.map.lat, city.map.lng]} zoom={city.map.zoom} />
        )}
        {children}
      </MapContainer>
    </div>
  )
}
