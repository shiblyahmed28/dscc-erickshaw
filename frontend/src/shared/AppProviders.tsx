import { useEffect, useState, type ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { createQueryClient, refetchOnLanguageChange } from '@/shared/api/queryClient'
import { CityProvider } from '@/shared/city/CityProvider'
import { ErrorBoundary } from '@/shared/ErrorBoundary'
import { initI18n } from '@/shared/i18n'
import { UiStyleProvider } from '@/shared/style/UiStyleProvider'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'
import { Toaster } from '@/shared/components/ui/sonner'

const i18n = initI18n()

/** Providers shared by all four apps: theme, i18n, server state, toasts, error boundary. */
export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient)
  useEffect(() => refetchOnLanguageChange(queryClient, i18n), [queryClient])
  return (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <UiStyleProvider>
            <CityProvider>
              <ErrorBoundary>{children}</ErrorBoundary>
            </CityProvider>
            <Toaster />
          </UiStyleProvider>
          {import.meta.env.DEV ? <ReactQueryDevtools buttonPosition="bottom-left" /> : null}
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>
  )
}
