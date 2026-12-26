import { QueryClient } from '@tanstack/react-query'
import { isApiError } from './errors'

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Retry once, but never on 4xx (the request itself is wrong).
        retry: (failureCount, error) => {
          if (isApiError(error) && error.status >= 400 && error.status < 500) return false
          return failureCount < 1
        },
        refetchOnWindowFocus: false,
      },
    },
  })
}

interface LanguageSource {
  language: string
  on: (event: 'languageChanged', listener: (lng: string) => void) => void
  off: (event: 'languageChanged', listener: (lng: string) => void) => void
}

/** The server answers some fields in the language of the screen (`Accept-Language`), so what was
 * fetched in the other language is asked for again. The event also fires for a city change. */
export function refetchOnLanguageChange(client: QueryClient, i18n: LanguageSource): () => void {
  let shown = i18n.language
  const listener = (lng: string) => {
    if (lng === shown) return
    shown = lng
    void client.invalidateQueries()
  }
  i18n.on('languageChanged', listener)
  return () => i18n.off('languageChanged', listener)
}
