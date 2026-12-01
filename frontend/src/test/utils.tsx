import type { ReactElement, ReactNode } from 'react'
import { render } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { createQueryClient } from '@/shared/api/queryClient'
import { cityVariables, DEFAULT_CITY } from '@/shared/city/city'
import i18n from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'

export function Providers({ children, route = '/' }: { children: ReactNode; route?: string }) {
  return (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={createQueryClient()}>
          <MemoryRouter initialEntries={[route]}>{children}</MemoryRouter>
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>
  )
}

export function renderWithProviders(ui: ReactElement, opts: { route?: string } = {}) {
  return render(ui, {
    wrapper: ({ children }) => <Providers route={opts.route ?? '/'}>{children}</Providers>,
  })
}

/** A raw locale string with the city's words filled in ({{cityName}}, {{cityShort}}, {{cityCode}}),
 * for a test that compares what is shown with the string in the locale file (today's city). */
export function cityWords(text: string, lang: 'bn' | 'en' = 'bn'): string {
  const v = cityVariables(DEFAULT_CITY, lang)
  return text
    .replaceAll('{{cityName}}', v.cityName)
    .replaceAll('{{cityShort}}', v.cityShort)
    .replaceAll('{{cityCode}}', v.cityCode)
}
