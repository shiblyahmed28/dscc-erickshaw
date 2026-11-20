import { screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { OFFICER_MENU } from '@/apps/officer/menu'
import { routes } from '@/apps/officer/routes'
import { render } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { QueryClientProvider } from '@tanstack/react-query'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  return render(
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={createQueryClient()}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>,
  )
}

describe('OfficerLayout', () => {
  it('renders every menu group and item from the config', async () => {
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const total = OFFICER_MENU.reduce((n, g) => n + g.items.length, 0)
    expect(within(nav).getAllByRole('link')).toHaveLength(total)
    expect(within(nav).getByText('নিবন্ধন')).toBeInTheDocument()
    expect(within(nav).getByText('প্রশাসন')).toBeInTheDocument()
  })

  it('highlights the active item', async () => {
    renderAt('/applications')
    const nav = await screen.findByRole('navigation')
    const active = within(nav).getByRole('link', { current: 'page' })
    expect(active).toHaveTextContent('আবেদনসমূহ')
  })

  it('shows the in-app 404 inside the layout for unknown paths', async () => {
    renderAt('/xyz')
    expect(await screen.findByText('পাতাটি পাওয়া যায়নি')).toBeInTheDocument()
    expect(screen.getByRole('navigation')).toBeInTheDocument()
  })

  it('shows the 403 page', async () => {
    renderAt('/403')
    expect(await screen.findByText('অনুমতি নেই')).toBeInTheDocument()
  })
})
