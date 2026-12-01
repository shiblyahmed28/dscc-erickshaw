import { useQuery } from '@tanstack/react-query'
import i18n from 'i18next'
import logo from '@/assets/dscc-logo.png'
import { apiFetch, apiUrl } from '@/shared/api/client'
import type { Lang } from '@/shared/i18n/format'

/** The corporation that runs the system, as `GET /api/v1/core/city/` returns it (X2.5). */
export interface City {
  code: string
  name_bn: string
  name_en: string
  short_bn: string
  short_en: string
  address_bn: string
  address_en: string
  website: string
  hotline: string
  /** `null`: the logo that ships with the app (`dscc-logo.png`). */
  logo_url: string | null
  map: { lat: number; lng: number; zoom: number }
}

/** Today's values: shown until the server answers (and when it cannot), and by the tests. The
 * server's settings win as soon as they arrive. */
export const DEFAULT_CITY: City = {
  code: 'DSCC',
  name_bn: 'ঢাকা দক্ষিণ সিটি কর্পোরেশন',
  name_en: 'Dhaka South City Corporation',
  short_bn: 'ডিএসসিসি',
  short_en: 'DSCC',
  address_bn: 'নগর ভবন, ঢাকা-১০০০',
  address_en: 'Nagar Bhaban, Dhaka-1000',
  website: 'www.dscc.gov.bd',
  hotline: '',
  logo_url: null,
  map: { lat: 23.72, lng: 90.41, zoom: 12 },
}

export const CITY_QUERY_KEY = ['city'] as const

/** The city, from the public endpoint (no sign-in needed). `DEFAULT_CITY` stands in until it loads. */
export function useCity(): City {
  const query = useQuery({
    queryKey: CITY_QUERY_KEY,
    queryFn: () => apiFetch<City>('/core/city/'),
    staleTime: 5 * 60_000,
    placeholderData: DEFAULT_CITY,
    retry: 1,
  })
  return query.data ?? DEFAULT_CITY
}

/** Where the logo image is: the uploaded file through the API, or the bundled image. */
export function cityLogoSrc(city: City): string {
  return city.logo_url ? apiUrl(city.logo_url.replace(/^\/api\/v1/, '')) : logo
}

/** The values the translation strings use: `{{cityName}}`, `{{cityShort}}` and `{{cityCode}}`. */
export function cityVariables(
  city: City,
  lang: Lang,
): { cityName: string; cityShort: string; cityCode: string } {
  return {
    cityName: lang === 'bn' ? city.name_bn : city.name_en,
    cityShort: lang === 'bn' ? city.short_bn : city.short_en,
    cityCode: city.code,
  }
}

let current: City = DEFAULT_CITY

/** Makes every translated string use this city (the language of the moment). */
export function applyCity(city: City): void {
  current = city
  const options = i18n.options
  options.interpolation = {
    ...options.interpolation,
    defaultVariables: cityVariables(city, i18n.language === 'en' ? 'en' : 'bn'),
  }
  // components re-render on this event, so they pick the new words up
  void i18n.emit('languageChanged', i18n.language)
}

/** After a language change the variables follow the new language (called once at i18n start). */
export function followLanguage(): void {
  i18n.on('languageChanged', (lng: string) => {
    const options = i18n.options
    options.interpolation = {
      ...options.interpolation,
      defaultVariables: cityVariables(current, lng === 'en' ? 'en' : 'bn'),
    }
  })
}
