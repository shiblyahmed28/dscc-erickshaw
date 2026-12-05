import { CircleMarker, Tooltip } from 'react-leaflet'
import { useTranslation } from 'react-i18next'
import { useLang } from '@/shared/i18n/useLang'
import type { GeoCollection } from '@/shared/map/geo'

const BLUE = '#1f6fd1'
const GREY = '#4b5563'
const AMBER = '#b45309'

/** X7.3: the licence status of a charging point or a parking area — a live licence keeps the
 * kind's colour, a suspended one is amber and an expired or missing one is grey. */
const STATUS_COLOUR: Record<string, string> = {
  ACTIVE: '',
  SUSPENDED: AMBER,
  EXPIRED: GREY,
  CANCELLED: GREY,
  CLOSED: GREY,
  NONE: GREY,
}

/** Charging points (blue) and parking areas (grey) as small markers with a name tooltip. */
export function PointsLayer({
  data,
  kind,
}: {
  data: GeoCollection | undefined
  kind: 'charging' | 'parking'
}) {
  const lang = useLang()
  const { t } = useTranslation('map')
  const base = kind === 'charging' ? BLUE : GREY
  return (
    <>
      {(data?.features ?? []).map((f) => {
        if (f.geometry.type !== 'Point') return null
        const [lon, lat] = f.geometry.coordinates as [number, number]
        const p = f.properties as {
          name_bn?: string
          name_en?: string
          licence_no?: string
          licence_status?: string
        }
        const licence = p.licence_status ?? 'NONE'
        const colour = STATUS_COLOUR[licence] ?? base
        const name = lang === 'bn' ? p.name_bn : p.name_en || p.name_bn
        const licenceText = p.licence_no
          ? t('garage.licence', { no: p.licence_no })
          : t('garage.noLicence')
        return (
          <CircleMarker
            key={String(f.id)}
            center={[lat, lon]}
            radius={6}
            pathOptions={{ color: colour, fillColor: colour, fillOpacity: 0.8, weight: 2 }}
          >
            <Tooltip>{`${name} · ${licenceText}`}</Tooltip>
          </CircleMarker>
        )
      })}
    </>
  )
}
