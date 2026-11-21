import { GeoJSON } from 'react-leaflet'
import { useLang } from '@/shared/i18n/useLang'
import { formatNumber } from '@/shared/i18n/format'
import type { GeoCollection, GeoFeature } from '@/shared/map/geo'
import type { MapWard, WardMetric } from '../types'

interface Props {
  data: GeoCollection | undefined
  wards: MapWard[]
  metric: WardMetric
}

/** Wards shaded by a metric: the darker, the more (the zone colour tints the border; the exact
 * number is in the tooltip, so shade is never the only signal). */
export function WardChoroplethLayer({ data, wards, metric }: Props) {
  const lang = useLang()
  if (!data) return null
  const byNumber = new Map(wards.map((w) => [w.number, w]))
  const max = Math.max(1, ...wards.map((w) => w[metric]))
  const key = `${metric}:${data.features.length}:${wards.map((w) => `${w.number}:${w[metric]}`).join(',')}`
  return (
    <GeoJSON
      key={key}
      data={data as never}
      style={(f) => {
        const feat = f as GeoFeature | undefined
        const w = byNumber.get(Number(feat?.properties?.number))
        const value = w ? w[metric] : 0
        const colour = String(feat?.properties?.colour_hex ?? '#555')
        return {
          color: colour,
          weight: 1,
          fillColor: '#0b6b4f',
          fillOpacity: 0.08 + 0.6 * (value / max),
        }
      }}
      onEachFeature={(feat, layer) => {
        const w = byNumber.get(Number((feat as GeoFeature).properties?.number))
        layer.bindTooltip(
          `${formatNumber(Number((feat as GeoFeature).properties?.number), lang)}: ${formatNumber(w ? w[metric] : 0, lang)}`,
        )
      }}
    />
  )
}
