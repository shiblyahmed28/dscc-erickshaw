import { GeoJSON, Tooltip } from 'react-leaflet'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { RIDE_COLOURS } from '@/shared/map/layerStyle'
import type { RideArea } from '../api/rideApi'

/** The outlines of the service areas on a map; a closed one is dashed. */
export function AreaShapes({ areas }: { areas: RideArea[] }) {
  const lang = useLang()
  return areas.map((a) => (
    <GeoJSON
      // Leaflet draws a shape once: a changed one needs a new layer
      key={`${a.id}:${a.is_active}:${JSON.stringify(a.boundary).length}`}
      data={a.boundary as never}
      style={{
        color: RIDE_COLOURS.area,
        weight: 2,
        fillOpacity: a.is_active ? 0.1 : 0,
        ...(a.is_active ? {} : { dashArray: '6 6' }),
      }}
    >
      <Tooltip>{pickLang({ ...a }, 'name', lang)}</Tooltip>
    </GeoJSON>
  ))
}
