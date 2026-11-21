import { CircleMarker, Tooltip } from 'react-leaflet'
import { useLang } from '@/shared/i18n/useLang'
import type { GeoCollection } from '@/shared/map/geo'

const BLUE = '#1f6fd1'
const GREY = '#4b5563'

/** Charging points (blue) and parking areas (grey) as small markers with a name tooltip. */
export function PointsLayer({
  data,
  kind,
}: {
  data: GeoCollection | undefined
  kind: 'charging' | 'parking'
}) {
  const lang = useLang()
  const colour = kind === 'charging' ? BLUE : GREY
  return (
    <>
      {(data?.features ?? []).map((f) => {
        if (f.geometry.type !== 'Point') return null
        const [lon, lat] = f.geometry.coordinates as [number, number]
        const p = f.properties as { name_bn?: string; name_en?: string }
        return (
          <CircleMarker
            key={String(f.id)}
            center={[lat, lon]}
            radius={6}
            pathOptions={{ color: colour, fillColor: colour, fillOpacity: 0.8, weight: 2 }}
          >
            <Tooltip>{lang === 'bn' ? p.name_bn : p.name_en || p.name_bn}</Tooltip>
          </CircleMarker>
        )
      })}
    </>
  )
}
