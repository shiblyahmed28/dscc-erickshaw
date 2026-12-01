import { act, screen, waitFor } from '@testing-library/react'
import i18n from 'i18next'
import { useTranslation } from 'react-i18next'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Logo } from '@/shared/layout/Logo'
import { renderWithProviders } from '@/test/utils'
import { applyCity, cityLogoSrc, cityVariables, DEFAULT_CITY, type City } from './city'
import { CityProvider } from './CityProvider'

// the test setup loads the i18n module (and so city.ts) before a vi.mock could apply: stub fetch
const fetchMock = vi.fn()
vi.stubGlobal('fetch', fetchMock)
const answer = (body: unknown) =>
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  )

const CCC: City = {
  ...DEFAULT_CITY,
  code: 'CCC',
  name_bn: 'চট্টগ্রাম সিটি কর্পোরেশন',
  name_en: 'Chattogram City Corporation',
  short_bn: 'সিসিসি',
  short_en: 'CCC',
  logo_url: '/api/v1/core/city/logo/?v=abc',
  map: { lat: 22.35, lng: 91.78, zoom: 11 },
}

function Words() {
  const { t } = useTranslation('common')
  return (
    <p>
      {t('app.org')} | {t('app.emblem')} | {t('dashboard.subtitle', { defaultValue: '' })}
    </p>
  )
}

afterEach(async () => {
  fetchMock.mockReset()
  await act(async () => {
    applyCity(DEFAULT_CITY)
    await i18n.changeLanguage('bn')
  })
})

describe('the city in the words and the logo (X2.5)', () => {
  it('gives the strings today’s values until the server answers', () => {
    fetchMock.mockReturnValue(new Promise(() => {}))
    renderWithProviders(<Words />)
    expect(screen.getByText(/ঢাকা দক্ষিণ সিটি কর্পোরেশন/)).toBeInTheDocument()
  })

  it('names the city in both languages and follows a language change', async () => {
    renderWithProviders(<Words />)
    await act(async () => applyCity(CCC))
    expect(screen.getByText(/চট্টগ্রাম সিটি কর্পোরেশন \| CCC/)).toBeInTheDocument() // bn emblem: the code
    await act(async () => {
      await i18n.changeLanguage('en')
    })
    expect(screen.getByText(/Chattogram City Corporation \| CCC/)).toBeInTheDocument()
    expect(screen.queryByText(/Dhaka South|DSCC/)).toBeNull()
  })

  it('fetches the public endpoint and applies it', async () => {
    answer(CCC)
    renderWithProviders(
      <CityProvider>
        <Words />
      </CityProvider>,
    )
    await waitFor(() => expect(screen.getByText(/চট্টগ্রাম সিটি কর্পোরেশন/)).toBeInTheDocument())
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/core/city/')
  })

  it('shows the uploaded logo, else the bundled one', async () => {
    expect(cityLogoSrc(DEFAULT_CITY)).not.toContain('/core/city/logo/')
    expect(cityLogoSrc(CCC)).toContain('/core/city/logo/?v=abc')
    expect(cityLogoSrc(CCC)).not.toContain('/api/v1/api/v1')
    answer(CCC)
    const { container } = renderWithProviders(<Logo />)
    await waitFor(() =>
      expect(container.querySelector('img')?.getAttribute('src')).toContain(
        '/core/city/logo/?v=abc',
      ),
    )
  })

  it('builds the three variables for each language', () => {
    expect(cityVariables(CCC, 'bn')).toEqual({
      cityName: 'চট্টগ্রাম সিটি কর্পোরেশন',
      cityShort: 'সিসিসি',
      cityCode: 'CCC',
    })
    expect(cityVariables(CCC, 'en').cityShort).toBe('CCC')
  })
})
