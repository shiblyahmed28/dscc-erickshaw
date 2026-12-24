import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import DashboardPage from '@/features/dashboard/pages/DashboardPage'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE, type UiStyle } from '@/shared/style/styles'

// nothing is answered: the banner must be there before and without the figures
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: () => new Promise(() => {}),
}))
vi.mock('react-oidc-context', () => ({ useAuth: () => ({ isAuthenticated: false }) }))
vi.mock('@/features/settings/components/ChassisProtectionBanner', () => ({
  ChassisProtectionBanner: () => <div data-testid="chassis-protection-banner" />,
}))

describe('X16: the chassis protection banner on the dashboard', () => {
  it.each<UiStyle>(['classic', 'nothi', 'poth'])('is drawn in the %s look', async (style) => {
    render(
      <I18nextProvider i18n={i18n}>
        <QueryClientProvider client={createQueryClient()}>
          <UiStyleContext.Provider
            value={{
              style,
              appearance: FALLBACK_APPEARANCE,
              choice: null,
              choose: () => {},
              adopt: () => {},
            }}
          >
            <MemoryRouter>
              <DashboardPage />
            </MemoryRouter>
          </UiStyleContext.Provider>
        </QueryClientProvider>
      </I18nextProvider>,
    )
    expect(await screen.findByTestId('chassis-protection-banner')).toBeInTheDocument()
  })
})
