import { render, screen, within } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { OFFICER_MENU } from '@/apps/officer/menu'
import { routes } from '@/apps/officer/routes'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const ALL_CODES = OFFICER_MENU.flatMap((g) => g.items.flatMap((i) => [i.permission].flat()))
const meWith = (permissions: string[], kind = 'MANUFACTURER') => ({
  data: { permissions, scopes: {}, all_scope_codes: permissions, organisation: { kind } },
  isError: false,
})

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

beforeEach(() => {
  mocks.me = meWith(ALL_CODES)
})

describe('OfficerLayout', () => {
  it('renders every menu group and item the user may open', async () => {
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const total = OFFICER_MENU.reduce((n, g) => n + g.items.length, 0)
    expect(within(nav).getAllByRole('link')).toHaveLength(total)
    expect(within(nav).getByText('নিবন্ধন')).toBeInTheDocument()
    expect(within(nav).getByText('প্রশাসন')).toBeInTheDocument()
  })

  it('hides the manufacturer portal from DSCC staff even when they hold every permission', async () => {
    mocks.me = meWith(ALL_CODES, 'DSCC')
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const portal = OFFICER_MENU.flatMap((g) => g.items).filter((i) => i.organisationKind)
    expect(portal).toHaveLength(3)
    expect(within(nav).getAllByRole('link')).toHaveLength(
      OFFICER_MENU.reduce((n, g) => n + g.items.length, 0) - portal.length,
    )
    expect(within(nav).queryByRole('link', { name: /my models|আমার মডেল/i })).toBeNull()
  })

  it('shows the manufacturer portal to the super admin, who acts as a manufacturer there', async () => {
    mocks.me = {
      data: { ...(meWith(ALL_CODES, 'DSCC').data as object), is_super_admin: true },
      isError: false,
    }
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(within(nav).getAllByRole('link')).toHaveLength(
      OFFICER_MENU.reduce((n, g) => n + g.items.length, 0),
    )
  })

  it('shows only permitted items and hides groups that end up empty', async () => {
    mocks.me = meWith(['page.dashboard', 'page.users'])
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(
      within(nav)
        .getAllByRole('link')
        .map((a) => a.textContent),
    ).toEqual(['ড্যাশবোর্ড', 'ব্যবহারকারী'])
    expect(within(nav).getByText('প্রশাসন')).toBeInTheDocument() // group with a visible item
    expect(within(nav).queryByText('নিবন্ধন')).toBeNull() // group without any
  })

  it('shows no menu entries while the permissions are unknown', async () => {
    mocks.me = { data: undefined, isError: false }
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(within(nav).queryAllByRole('link')).toHaveLength(0)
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

  it('opens the 403 page instead of a screen the user may not use', async () => {
    mocks.me = meWith(['page.dashboard'])
    renderAt('/applications')
    expect(await screen.findByText('অনুমতি নেই')).toBeInTheDocument()
  })

  it('opens a screen the user may use', async () => {
    mocks.me = meWith(['page.dashboard', 'page.applications'])
    renderAt('/applications')
    expect(await screen.findAllByText('আবেদনসমূহ')).not.toHaveLength(0)
    expect(screen.queryByText('অনুমতি নেই')).toBeNull()
  })

  it('waits for the permissions before deciding', async () => {
    mocks.me = { data: undefined, isError: false }
    renderAt('/applications')
    expect((await screen.findAllByRole('status')).length).toBeGreaterThan(0)
    expect(screen.queryByText('অনুমতি নেই')).toBeNull()
  })
})
