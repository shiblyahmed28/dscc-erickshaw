import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { GeoCollection } from './geo'
import { GeoJsonLayer } from './GeoJsonLayer'

/** Operating zones: polygons in the zone colour (25% fill) with the area code as a label,
 * unless something else names the zones there (the badges). */
export function ZoneLayer({ data, labels = true }: { data: GeoCollection; labels?: boolean }) {
  const lang = useLang()
  return (
    <GeoJsonLayer
      kind="zones"
      data={data}
      {...(labels ? { labelOf: (f) => pickLang(f.properties, 'area_code', lang) } : {})}
    />
  )
}
