import { useTranslation } from 'react-i18next'
import { useZonesGeoJson } from '@/features/geo/api/geoApi'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION } from '@/shared/map/geo'
import { ZoneLayer } from '@/shared/map/ZoneLayer'

/** Compact zone map (the full map page is P5.3). */
export function ZoneMapCard() {
  const { t } = useTranslation('dashboard')
  const shapes = useZonesGeoJson()
  const data = shapes.data ?? EMPTY_COLLECTION
  return (
    <section
      aria-label={t('zones.map')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-3"
    >
      <h3 className="m-0 text-sm font-semibold">{t('zones.map')}</h3>
      <BaseMap bounds={boundsOf(data)} label={t('zones.map')} className="h-72">
        <ZoneLayer data={data} />
      </BaseMap>
    </section>
  )
}
