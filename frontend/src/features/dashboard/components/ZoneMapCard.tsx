import { useTranslation } from 'react-i18next'
import { useZonesGeoJson } from '@/features/geo/api/geoApi'
import { ZoneBadgesLayer } from '@/features/map/components/ZoneBadgesLayer'
import type { MapZone } from '@/features/map/types'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION } from '@/shared/map/geo'
import { ZoneLayer } from '@/shared/map/ZoneLayer'
import type { ZoneSummary } from '../types'

interface Props {
  zones: ZoneSummary[]
  /** Click a zone badge to filter the dashboard by that zone. */
  onSelect: (zoneId: string) => void
}

/** Compact zone map: zones in their colours with the badges of the full map; a click on a badge
 * filters the dashboard (the full page is `/map`). */
export function ZoneMapCard({ zones, onSelect }: Props) {
  const { t } = useTranslation('dashboard')
  const shapes = useZonesGeoJson()
  const data = shapes.data ?? EMPTY_COLLECTION
  const badges = zones.map((z) => ({
    ...z,
    label_point: (z as ZoneSummary & Pick<MapZone, 'label_point'>).label_point ?? null,
  }))
  return (
    <section
      aria-label={t('zones.map')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-3"
    >
      <h3 className="m-0 text-sm font-semibold">{t('zones.map')}</h3>
      <BaseMap bounds={boundsOf(data)} label={t('zones.map')} className="h-72">
        <ZoneLayer data={data} labels={false} />
        <ZoneBadgesLayer compact zones={badges} onSelect={(z) => onSelect(z.op_zone_id)} />
      </BaseMap>
    </section>
  )
}
