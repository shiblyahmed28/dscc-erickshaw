import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import licencesBn from '@/locales/bn/licences.json'
import manufacturerBn from '@/locales/bn/manufacturer.json'
import manufacturerEn from '@/locales/en/manufacturer.json'
import { apiFetch } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { PlacesPage } from './PlacesPage'

vi.mock('@/shared/api/client', async (orig) => {
  const real = await orig<typeof import('@/shared/api/client')>()
  return {
    ...real,
    apiFetch: vi.fn((path: string, init?: Parameters<typeof real.apiFetch>[1]) => {
      if (path === '/geo/garages/')
        return Promise.resolve([
          {
            id: 'g1',
            garage_no: 'DSCC-GAR-2026-000012',
            name_bn: 'নমুনা গ্যারেজ',
            name_en: 'Sample garage',
            ward_number: 7,
            colour_hex: '#000000',
            op_zone_code: 'Z1',
            capacity: 20,
            licence_no: 'LIC-1',
            licence_status: 'SUSPENDED',
            status: 'APPROVED',
          },
        ])
      if (path.startsWith('/geo/garages/geojson'))
        return Promise.resolve({ type: 'FeatureCollection', features: [] })
      return real.apiFetch(path, init)
    }),
  }
})

describe('by-hand findings on wording and numbers', () => {
  // the officer list showed the number in Bangla digits and the licence status as a code
  it('shows a garage number as issued and the licence status in words', async () => {
    renderWithProviders(<PlacesPage kind="garage" />)
    expect(await screen.findByText('DSCC-GAR-2026-000012')).toBeInTheDocument()
    expect(screen.getByText(licencesBn.statuses.SUSPENDED)).toBeInTheDocument()
    expect(screen.queryByText('SUSPENDED')).not.toBeInTheDocument()
  })

  it('tells a person where to search a NID, not how the request is built', async () => {
    const caught: unknown = await apiFetch('/persons/owners/?search=1853949922713').catch(
      (e: unknown) => e,
    )
    const refusal = caught as ApiError
    expect(refusal).toBeInstanceOf(ApiError)
    expect(refusal.messageBn).toContain('Ctrl K')
    expect(refusal.messageEn).toContain('Ctrl K')
    expect(refusal.messageEn).not.toContain('request body')
  })

  it('does not call the model of a later application the first model', () => {
    expect(manufacturerBn.application.section.model).toBe('মডেল')
    expect(manufacturerEn.application.section.model).toBe('Model')
  })
})
