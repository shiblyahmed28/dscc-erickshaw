import L from 'leaflet'
import type { Feature, FeatureCollection, Geometry } from 'geojson'

export type GeoCollection = FeatureCollection<Geometry, Record<string, unknown>>
export type GeoFeature = Feature<Geometry, Record<string, unknown>>

export const EMPTY_COLLECTION: GeoCollection = { type: 'FeatureCollection', features: [] }

/** Bounds of a collection, or null when it has no shapes. */
export function boundsOf(
  data: GeoCollection | GeoFeature | Geometry | null | undefined,
): L.LatLngBounds | null {
  if (!data) return null
  const bounds = L.geoJSON(data as never).getBounds()
  return bounds.isValid() ? bounds : null
}

type Ring = number[][]

function inRing(lon: number, lat: number, ring: Ring): boolean {
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i] as [number, number]
    const [xj, yj] = ring[j] as [number, number]
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside
  }
  return inside
}

function inPolygon(lon: number, lat: number, rings: Ring[]): boolean {
  const [outer, ...holes] = rings
  return !!outer && inRing(lon, lat, outer) && !holes.some((h) => inRing(lon, lat, h))
}

/** The feature of a polygon collection that contains the point (first match), for map previews.
 *  The server decides the real ward when the form is saved. */
export function featureAt(
  data: GeoCollection | undefined,
  lon: number,
  lat: number,
): GeoFeature | null {
  for (const f of data?.features ?? []) {
    const g = f.geometry
    if (g.type === 'Polygon' && inPolygon(lon, lat, g.coordinates)) return f
    if (g.type === 'MultiPolygon' && g.coordinates.some((p) => inPolygon(lon, lat, p))) return f
  }
  return null
}
