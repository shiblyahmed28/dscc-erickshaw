import type { LonLat } from '@/shared/map/LocationPicker'

/** The corners as a GeoJSON polygon; empty below three. */
export function polygonOf(corners: LonLat[]): string {
  if (corners.length < 3) return ''
  const ring = [...corners, ...corners.slice(0, 1)].map((c) => [c.lon, c.lat])
  return JSON.stringify({ type: 'Polygon', coordinates: [ring] })
}
