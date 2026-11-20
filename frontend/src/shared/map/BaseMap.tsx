import 'leaflet/dist/leaflet.css'
import type L from 'leaflet'
import { useEffect, type ReactNode } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import { cn } from '@/shared/utils/cn'

/** Dhaka South, used until the layers tell the map where to look. */
const DEFAULT_CENTER: [number, number] = [23.72, 90.41]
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

/**
 * Leaflet map on OpenStreetMap tiles (ADR-012). The tile server comes from `VITE_MAP_TILE_URL`
 * (development uses the public OSM server; production needs its own) and the attribution is
 * always shown.
 */
export function BaseMap({ children, bounds, className, label }: Props) {
  const tiles = import.meta.env.VITE_MAP_TILE_URL || OSM_TILES
  return (
    <div
      role="region"
      aria-label={label}
      className={cn('h-[360px] overflow-hidden rounded-xl border border-line', className)}
    >
      <MapContainer
        center={DEFAULT_CENTER}
        zoom={12}
        scrollWheelZoom
        className="size-full"
        attributionControl
      >
        <TileLayer url={tiles} attribution={ATTRIBUTION} />
        {bounds ? <FitBounds bounds={bounds} /> : null}
        {children}
      </MapContainer>
    </div>
  )
}
