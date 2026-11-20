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
