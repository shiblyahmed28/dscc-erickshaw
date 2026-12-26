import type { PathOptions } from 'leaflet'
import type { GeoFeature } from './geo'

export type LayerKind =
  'zones' | 'wards' | 'admin-zones' | 'routes' | 'restricted-roads' | 'slow-areas'

const RED = '#D62839' // restricted roads read as "forbidden" in every theme
const AMBER = '#C98A00'

/** Map styling per layer kind (docs/UI_GUIDE.md §1: zone colours come from the data). */
export function styleFor(
  kind: LayerKind,
  feature: GeoFeature | undefined,
  highlighted: boolean,
): PathOptions {
  const colour = String(feature?.properties?.colour_hex ?? '#555555')
  switch (kind) {
    case 'zones':
      return { color: colour, weight: 2, fillColor: colour, fillOpacity: 0.25 }
    case 'wards':
      return highlighted
        ? { color: '#000000', weight: 3, fillColor: colour, fillOpacity: 0.55 }
        : { color: colour, weight: 1, fillColor: colour, fillOpacity: 0.2 }
    case 'admin-zones':
      return { color: '#1f2937', weight: 2, fill: false, dashArray: '6 4' }
    case 'routes':
      return { color: colour, weight: 4, opacity: 0.9 }
    case 'restricted-roads':
      return { color: RED, weight: 4, dashArray: '8 6' }
    case 'slow-areas':
      return { color: AMBER, weight: 2, fillColor: AMBER, fillOpacity: 0.35, dashArray: '2 4' }
  }
}

/** DSCC Ride (RD1.1): the landmarks and the outlines of the service areas. */
export const RIDE_COLOURS = {
  area: '#0f766e',
  place: '#b91c1c',
  closedPlace: '#6b7280',
  placeEdge: '#ffffff',
} as const
