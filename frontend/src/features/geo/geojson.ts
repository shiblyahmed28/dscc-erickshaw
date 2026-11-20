import type { Geometry } from 'geojson'

export type GeometryKind = 'lines' | 'polygons'
export type GeometryResult =
  { ok: true; geometry: Geometry } | { ok: false; error: 'empty' | 'json' | 'type' | 'coordinates' }

const ACCEPTED: Record<GeometryKind, string[]> = {
  lines: ['LineString', 'MultiLineString'],
  polygons: ['Polygon', 'MultiPolygon'],
}

function hasCoordinates(value: unknown): boolean {
  if (!Array.isArray(value) || value.length === 0) return false
  if (typeof value[0] === 'number')
    return value.length >= 2 && value.every((n) => Number.isFinite(n))
  return value.every(hasCoordinates)
}

/**
 * Reads pasted or uploaded GeoJSON (geometry, Feature or single-feature collection) and checks that
 * it is the right kind. The server validates everything again (validity, DSCC bounding box).
 */
export function parseGeometry(text: string, kind: GeometryKind): GeometryResult {
  if (text.trim() === '') return { ok: false, error: 'empty' }
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    return { ok: false, error: 'json' }
  }
  let g = data as {
    type?: string
    geometry?: unknown
    features?: unknown[]
    coordinates?: unknown
  } | null
  if (g?.type === 'FeatureCollection' && Array.isArray(g.features) && g.features.length === 1) {
    g = g.features[0] as typeof g
  }
  if (g?.type === 'Feature') g = g.geometry as typeof g
  if (!g || typeof g !== 'object' || typeof g.type !== 'string') return { ok: false, error: 'type' }
  if (!ACCEPTED[kind].includes(g.type)) return { ok: false, error: 'type' }
  if (!hasCoordinates(g.coordinates)) return { ok: false, error: 'coordinates' }
  return { ok: true, geometry: g as unknown as Geometry }
}
