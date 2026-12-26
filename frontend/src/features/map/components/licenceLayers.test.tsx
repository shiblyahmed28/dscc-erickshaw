import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { GarageClusterLayer } from './GarageClusterLayer'
import { PointsLayer } from './PointsLayer'
import type { GeoCollection } from '@/shared/map/geo'

// the cluster layer draws on a Leaflet map; here the markers are plain divs
const markers: { html: string; title: string }[] = []
type ClusterIcon = (c: { getChildCount: () => number }) => { options: { html: string } }
let clusterIcon: ClusterIcon | undefined
vi.mock('leaflet.markercluster', () => ({}))
vi.mock('leaflet', () => ({
  default: {
    divIcon: (opts: { html: string }) => ({ options: opts }),
    markerClusterGroup: (opts: { iconCreateFunction: ClusterIcon }) => {
      clusterIcon = opts.iconCreateFunction
      return {
        addLayer: (m: { getIcon: () => { options: { html: string } } }) =>
          markers.push({
            html: m.getIcon().options.html,
            title: '',
          }),
      }
    },
    marker: (latlng: number[], opts: { icon: { options: { html: string } }; title: string }) => ({
      getIcon: () => opts.icon,
      on: () => undefined,
      latlng,
    }),
  },
}))
vi.mock('react-leaflet', () => ({
  useMap: () => ({ addLayer: vi.fn(), removeLayer: vi.fn() }),
  CircleMarker: ({
    children,
    pathOptions,
  }: {
    children?: React.ReactNode
    pathOptions?: { color?: string }
  }) => (
    <div data-testid="circle" data-colour={pathOptions?.color}>
      {children}
    </div>
  ),
  Tooltip: ({ children }: { children?: React.ReactNode }) => <span>{children}</span>,
}))

const garageFeature = (
  licence_status: string,
  licence_no = 'DSCC-GRL-2026-00001',
  colour_hex?: string,
) => ({
  type: 'Feature' as const,
  id: 'g1',
  geometry: { type: 'Point' as const, coordinates: [90.4, 23.7] },
  properties: {
    name_bn: 'গ্যারেজ',
    name_en: 'Garage',
    garage_no: 'GAR-000001',
    capacity: 10,
    licence_no,
    licence_status,
    colour_hex,
  },
})

describe('the map shows the licence status (X7.3)', () => {
  it('counts the garages of a cluster in Bangla digits (B-124)', () => {
    const data = {
      type: 'FeatureCollection',
      features: [garageFeature('ACTIVE')],
    } as unknown as GeoCollection
    renderWithProviders(<GarageClusterLayer data={data} lang="bn" onSelect={() => undefined} />)
    expect(clusterIcon?.({ getChildCount: () => 12 }).options.html).toContain('১২')
  })

  it('a licensed garage keeps the zone colour', () => {
    markers.length = 0
    const data = {
      type: 'FeatureCollection',
      features: [garageFeature('ACTIVE', 'DSCC-GRL-2026-00001', '#22c55e')],
    } as unknown as GeoCollection
    renderWithProviders(<GarageClusterLayer data={data} lang="en" onSelect={() => undefined} />)
    expect(markers[0]?.html).toContain('#22c55e')
  })

  it('a licensed garage with no zone colour is not drawn in the unlicensed grey', () => {
    markers.length = 0
    const data = {
      type: 'FeatureCollection',
      features: [garageFeature('ACTIVE')],
    } as unknown as GeoCollection
    renderWithProviders(<GarageClusterLayer data={data} lang="en" onSelect={() => undefined} />)
    expect(markers[0]?.html).toContain('#1f6fd1')
    expect(markers[0]?.html).not.toContain('#6b7280')
  })

  it('a suspended garage is drawn in amber', () => {
    markers.length = 0
    const data = {
      type: 'FeatureCollection',
      features: [garageFeature('SUSPENDED')],
    } as unknown as GeoCollection
    renderWithProviders(<GarageClusterLayer data={data} lang="en" onSelect={() => undefined} />)
    expect(markers[0]?.html).toContain('#b45309')
  })

  it('an expired or unlicensed garage is drawn in grey', () => {
    for (const status of ['EXPIRED', 'CANCELLED', 'NONE']) {
      markers.length = 0
      const data = {
        type: 'FeatureCollection',
        features: [garageFeature(status)],
      } as unknown as GeoCollection
      renderWithProviders(<GarageClusterLayer data={data} lang="en" onSelect={() => undefined} />)
      expect(markers[0]?.html).toContain('#6b7280')
    }
  })

  it('a charging point shows its licence number in the tooltip', () => {
    const data = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature' as const,
          id: 'c1',
          geometry: { type: 'Point' as const, coordinates: [90.4, 23.7] },
          properties: {
            name_bn: 'চার্জিং',
            name_en: 'Charging',
            licence_no: 'DSCC-CPL-2026-00001',
            licence_status: 'ACTIVE',
          },
        },
      ],
    } as unknown as GeoCollection
    renderWithProviders(<PointsLayer data={data} kind="charging" />)
    expect(screen.getByText(/DSCC-CPL-2026-00001/)).toBeInTheDocument()
  })

  it('a charging point without a licence says so', () => {
    const data = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature' as const,
          id: 'c1',
          geometry: { type: 'Point' as const, coordinates: [90.4, 23.7] },
          properties: { name_bn: 'চার্জিং', name_en: 'Charging', licence_status: 'NONE' },
        },
      ],
    } as unknown as GeoCollection
    renderWithProviders(<PointsLayer data={data} kind="charging" />)
    expect(screen.getByText(/লাইসেন্স নেই/)).toBeInTheDocument()
  })
})
