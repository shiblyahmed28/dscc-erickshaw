import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import 'leaflet.markercluster/dist/MarkerCluster.Default.css'
import L from 'leaflet'
import { useEffect } from 'react'
import { useMap } from 'react-leaflet'
import { formatNumber, type Lang } from '@/shared/i18n/format'
import type { GeoCollection } from '@/shared/map/geo'
import type { GarageFeatureProps } from '../types'

interface Props {
  data: GeoCollection | undefined
  lang: Lang
  onSelect: (id: string) => void
  /** The garage the search found: its marker is drawn highlighted. */
  highlight?: string | null
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Garages as clustered markers (capacity on the marker, a bolt when it has charging). Clicking
 * one calls `onSelect` with its id; the vehicles drawer opens from there. */
export function GarageClusterLayer({ data, lang, onSelect, highlight }: Props) {
  const map = useMap()
  useEffect(() => {
    if (!data) return
    const group = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 50 })
    for (const f of data.features) {
      if (f.geometry.type !== 'Point') continue
      const [lon, lat] = f.geometry.coordinates as [number, number]
      const p = f.properties as unknown as GarageFeatureProps & { colour_hex?: string }
      const id = String(f.id)
      const name = lang === 'bn' ? p.name_bn : p.name_en || p.name_bn
      const icon = L.divIcon({
        html:
          `<div class="grid min-h-8 min-w-8 place-items-center rounded-full border-2 bg-white px-1 text-[11px] font-bold text-black shadow ${id === highlight ? 'ring-4 ring-black' : ''}" ` +
          `style="border-color:${esc(p.colour_hex ?? '#555')}">${formatNumber(p.capacity ?? 0, lang)}${p.has_charging ? '⚡' : ''}</div>`,
        className: 'dscc-garage',
        iconSize: [34, 34],
      })
      const marker = L.marker([lat, lon], { icon, title: `${p.garage_no} ${name}`, keyboard: true })
      marker.on('click', () => onSelect(id))
      group.addLayer(marker)
    }
    map.addLayer(group)
    return () => {
      map.removeLayer(group)
    }
  }, [map, data, lang, onSelect, highlight])
  return null
}
