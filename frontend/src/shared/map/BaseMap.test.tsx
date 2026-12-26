import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { ATTRIBUTION, BaseMap } from './BaseMap'
import { styleFor } from './layerStyle'

describe('BaseMap', () => {
  it('always shows the OpenStreetMap attribution', () => {
    renderWithProviders(<BaseMap label="test map" />)
    expect(screen.getByRole('region', { name: 'test map' })).toBeInTheDocument()
    expect(document.querySelector('.leaflet-control-attribution')?.textContent).toContain(
      ATTRIBUTION,
    )
  })

  it('keeps the layers of the map below the top bar and dialogs (B-162)', () => {
    renderWithProviders(<BaseMap label="test map" />)
    expect(screen.getByRole('region', { name: 'test map' })).toHaveClass('isolate')
  })
})

describe('layer styles', () => {
  const feature = {
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [0, 0] },
    properties: { colour_hex: '#7B4BC4' },
  } as never

  it('uses the zone colour from the data for zones, wards and routes', () => {
    expect(styleFor('zones', feature, false)).toMatchObject({
      color: '#7B4BC4',
      fillColor: '#7B4BC4',
      fillOpacity: 0.25,
    })
    expect(styleFor('wards', feature, false)).toMatchObject({ fillColor: '#7B4BC4', weight: 1 })
    expect(styleFor('wards', feature, true)).toMatchObject({ weight: 3 })
    expect(styleFor('routes', feature, false)).toMatchObject({ color: '#7B4BC4' })
  })

  it('draws restricted roads red and dashed and slow areas amber', () => {
    expect(styleFor('restricted-roads', feature, false)).toMatchObject({
      color: '#D62839',
      dashArray: '8 6',
    })
    expect(styleFor('slow-areas', feature, false)).toMatchObject({ color: '#C98A00' })
  })
})
