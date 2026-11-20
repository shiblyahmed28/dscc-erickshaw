import type { ReactElement, ReactNode } from 'react'
import { render } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { createQueryClient } from '@/shared/api/queryClient'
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
