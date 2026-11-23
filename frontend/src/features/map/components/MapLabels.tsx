import L from 'leaflet'
import { useMemo } from 'react'
import { Marker } from 'react-leaflet'
import type { LabelItem } from '../lib/labels'

const esc = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** Text labels on the map (ward numbers, administrative zones, area names). They are not
 * interactive: the name is also in the shape's own tooltip or the search result. */
export function MapLabels({
  items,
  tone,
}: {
  items: LabelItem[]
  tone: 'ward' | 'admin' | 'area'
}) {
  const cls =
    tone === 'admin'
      ? 'text-[13px] font-bold uppercase tracking-wide text-slate-800'
      : tone === 'ward'
        ? 'text-[12px] font-semibold text-slate-900'
        : 'text-[11px] text-slate-700'
  return (
    <>
      {items.map((i) => (
        <LabelMarker key={i.key} item={i} cls={cls} />
      ))}
    </>
  )
}

function LabelMarker({ item, cls }: { item: LabelItem; cls: string }) {
  const icon = useMemo(
    () =>
      L.divIcon({
        className: 'dscc-map-label',
        html: `<span class="${cls}" style="white-space:nowrap;text-shadow:0 0 3px #fff,0 0 3px #fff">${esc(item.text)}</span>`,
        iconSize: [0, 0],
      }),
    [item.text, cls],
  )
  return <Marker position={[item.lat, item.lon]} icon={icon} interactive={false} keyboard={false} />
}
