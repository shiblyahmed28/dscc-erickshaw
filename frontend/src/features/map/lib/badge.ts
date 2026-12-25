import L from 'leaflet'
import { formatNumber, type Lang } from '@/shared/i18n/format'
import type { MapZone } from '../types'

const esc = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** The zone badge: code and name, then registered · eligible · operating now (observed). Numbers
 * use Bangla digits in `bn`; the zone colour only draws the border (never the only signal). */
export function badgeHtml(z: MapZone, lang: Lang, labels: { observed: string }): string {
  const n = (v: number) => formatNumber(v, lang)
  const name = lang === 'bn' ? z.name_bn : z.name_en || z.name_bn
  return (
    `<div class="rounded-lg border-2 bg-white px-2 py-1 text-[12px] leading-tight text-black shadow" ` +
    `style="border-color:${esc(z.colour_hex)};width:150px" data-zone="${esc(z.code)}">` +
    `<b style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(z.code)} · ${esc(name)}</b>` +
    `<span>${n(z.registered)} · ${n(z.eligible)} · ${n(z.observed)}</span>` +
    `<span class="sr-only"> ${esc(labels.observed)}</span></div>`
  )
}

/** On a small map: the zone and its registered vehicles only, so that the badges stay apart. */
export function compactBadgeHtml(z: MapZone, lang: Lang): string {
  return (
    `<div class="rounded-md border-2 bg-white px-1 text-center text-[11.5px] leading-tight text-black shadow" ` +
    `style="border-color:${esc(z.colour_hex)};width:52px;white-space:nowrap" data-zone="${esc(z.code)}">` +
    `${esc(z.code)} · <b>${formatNumber(z.registered, lang)}</b></div>`
  )
}

export function compactBadgeIcon(z: MapZone, lang: Lang): L.DivIcon {
  return L.divIcon({
    html: compactBadgeHtml(z, lang),
    className: 'dscc-badge',
    iconSize: [52, 20],
    iconAnchor: [26, 10],
  })
}

export function badgeIcon(z: MapZone, lang: Lang, labels: { observed: string }): L.DivIcon {
  return L.divIcon({
    html: badgeHtml(z, lang, labels),
    className: 'dscc-badge',
    iconSize: [150, 40],
    iconAnchor: [75, 20],
  })
}
