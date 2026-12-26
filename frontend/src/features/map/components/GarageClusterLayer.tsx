import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import 'leaflet.markercluster/dist/MarkerCluster.Default.css'
import L from 'leaflet'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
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

/** X7.3: the licence status colours the marker's border — a licensed garage keeps the zone
 * colour, a suspended one is drawn in amber and an expired or unlicensed one in grey. */
const BORDER: Record<string, string> = {
  SUSPENDED: '#b45309',
  EXPIRED: '#6b7280',
  CANCELLED: '#6b7280',
  CLOSED: '#6b7280',
  NONE: '#6b7280',
}
/** A licensed garage with no zone colour still gets the map's base colour — never the grey,
 * which the legend gives to the unlicensed. */
const LICENSED = '#1f6fd1'

/** Garages as clustered markers (capacity on the marker, a bolt when it has charging, the
 * licence status on the border). Clicking one calls `onSelect` with its id; the vehicles drawer
 * opens from there. */
export function GarageClusterLayer({ data, lang, onSelect, highlight }: Props) {
  const map = useMap()
  const { t } = useTranslation('map')
  useEffect(() => {
    if (!data) return
    const group = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      // the plugin writes the count in Latin digits; its own look is kept
      iconCreateFunction: (cluster) => {
        const n = cluster.getChildCount()
        const size = n < 10 ? 'small' : n < 100 ? 'medium' : 'large'
        return L.divIcon({
          html: `<div><span>${formatNumber(n, lang)}</span></div>`,
          className: `marker-cluster marker-cluster-${size}`,
          iconSize: [40, 40],
        })
      },
    })
    for (const f of data.features) {
      if (f.geometry.type !== 'Point') continue
      const [lon, lat] = f.geometry.coordinates as [number, number]
      const p = f.properties as unknown as GarageFeatureProps & { colour_hex?: string }
      const id = String(f.id)
      const name = lang === 'bn' ? p.name_bn : p.name_en || p.name_bn
      const licence = p.licence_status ?? 'NONE'
      const border = BORDER[licence] ?? p.colour_hex ?? LICENSED
      const free =
        p.free_places === null || p.free_places === undefined
          ? t('garage.noLimit')
          : t('garage.freePlaces', { count: formatNumber(p.free_places, lang) })
      const licenceText = p.licence_no
        ? t('garage.licence', { no: p.licence_no })
        : t('garage.noLicence')
      const tooltip = `${p.garage_no} ${name} · ${licenceText} · ${free}`
      const icon = L.divIcon({
        html:
          `<div class="grid min-h-8 min-w-8 place-items-center rounded-full border-2 bg-white px-1 text-[11px] font-bold text-black shadow ${id === highlight ? 'ring-4 ring-black' : ''}" ` +
          `style="border-color:${esc(border)}">${formatNumber(p.capacity ?? 0, lang)}${p.has_charging ? '⚡' : ''}</div>`,
        className: 'dscc-garage',
        iconSize: [34, 34],
      })
      const marker = L.marker([lat, lon], { icon, title: tooltip, keyboard: true })
      marker.on('click', () => onSelect(id))
      group.addLayer(marker)
    }
    map.addLayer(group)
    return () => {
      map.removeLayer(group)
    }
  }, [map, data, lang, onSelect, highlight, t])
  return null
}
