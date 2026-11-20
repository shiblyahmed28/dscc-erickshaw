import { CircleMarker, Tooltip } from 'react-leaflet'
import type { GeoCollection } from '@/shared/map/geo'

/** Places as colour-coded circle markers (zone colour); a tooltip carries the name. */
export function PlacesLayer({
  data,
  labelOf,
}: {
  data: GeoCollection
  labelOf: (props: Record<string, unknown>) => string
}) {
  return (
    <>
      {data.features.map((f) => {
        if (f.geometry.type !== 'Point') return null
        const [lon, lat] = f.geometry.coordinates as [number, number]
        const colour = String(f.properties?.colour_hex ?? '#1f6fd1')
        return (
          <CircleMarker
            key={String(f.id)}
            center={[lat, lon]}
            radius={8}
            pathOptions={{ color: '#ffffff', weight: 2, fillColor: colour, fillOpacity: 0.95 }}
          >
            <Tooltip>{labelOf(f.properties ?? {})}</Tooltip>
          </CircleMarker>
        )
      })}
    </>
  )
}
