import type { GeoCollection } from '@/shared/map/geo'

export interface LabelItem {
  key: string
  lat: number
  lon: number
  text: string
}

/** Label items from a GeoJSON collection whose features carry ``lat`` / ``lon`` properties. */
export function labelsOf(
  data: GeoCollection | undefined,
  text: (props: Record<string, unknown>) => string,
): LabelItem[] {
  if (!data) return []
  return data.features.flatMap((f) => {
    const p = (f.properties ?? {}) as Record<string, unknown>
    const lat = Number(p.lat)
    const lon = Number(p.lon)
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return []
    return [{ key: String(f.id ?? `${lat},${lon}`), lat, lon, text: text(p) }]
  })
}
