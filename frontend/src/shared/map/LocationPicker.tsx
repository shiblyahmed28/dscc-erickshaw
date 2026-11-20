import { CircleMarker, useMapEvents } from 'react-leaflet'
import { BaseMap } from './BaseMap'
import type { ReactNode } from 'react'

export interface LonLat {
  lon: number
  lat: number
}

function ClickToPlace({ onPick }: { onPick: (p: LonLat) => void }) {
  useMapEvents({
    click(e) {
      onPick({ lon: Number(e.latlng.lng.toFixed(6)), lat: Number(e.latlng.lat.toFixed(6)) })
    },
  })
  return null
}

interface Props {
  value: LonLat | null
  onChange: (p: LonLat) => void
  label: string
  /** Extra layers (ward outlines, other places) drawn under the pin. */
  children?: ReactNode
  className?: string
}

/**
 * Map where a click places (or moves) one pin. The pin is a plain circle marker, so no marker image
 * assets are needed. The accessible fields next to the map stay the keyboard path.
 */
export function LocationPicker({ value, onChange, label, children, className }: Props) {
  return (
    <BaseMap label={label} {...(className ? { className } : {})}>
      {children}
      <ClickToPlace onPick={onChange} />
      {value ? (
        <CircleMarker
          center={[value.lat, value.lon]}
          radius={9}
          pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#b91c1c', fillOpacity: 1 }}
        />
      ) : null}
    </BaseMap>
  )
}
