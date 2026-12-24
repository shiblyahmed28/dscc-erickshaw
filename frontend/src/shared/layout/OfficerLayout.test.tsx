import { render, screen, within } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { createMemoryRouter, RouterProvider } from 'react-router'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ALL_MENU_ITEMS,
  MODULES,
  OFFICER_MENU,
  SETTINGS_ANY,
  isSettingsRight,
  SETTINGS_HUB,
} from '@/apps/officer/menu'
import { routes } from '@/apps/officer/routes'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'
import { visibleGroups } from './menuFilter'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const ALL_CODES = OFFICER_MENU.flatMap((g) =>
  g.items.flatMap((i) => [i.permission, i.alsoAny ?? []].flat()),
)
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
  localStorage.clear()
})

// X3.5: every module group also has a link to its landing page
const linkCount = (groups = OFFICER_MENU) =>
  groups.reduce((n, g) => n + g.items.length, 0) + groups.filter((g) => g.key).length

describe('OfficerLayout', () => {
  it('renders every menu group and item the user may open', async () => {
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    // the default user is a manufacturer, who has no city dashboard (ADR-X85)
    expect(within(nav).getAllByRole('link')).toHaveLength(linkCount() - 1)
    expect(within(nav).getByText('নিবন্ধন')).toBeInTheDocument()
    expect(within(nav).getByText('প্রশাসন')).toBeInTheDocument()
  })

  it('hides the manufacturer portal from DSCC staff even when they hold every permission', async () => {
    mocks.me = meWith(ALL_CODES, 'DSCC')
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const portal = OFFICER_MENU.flatMap((g) => g.items).filter((i) => i.organisationKind)
    // my models, my chassis, my licence, and X13.2's chassis chips (a new portal page)
    expect(portal).toHaveLength(4)
    expect(within(nav).getAllByRole('link')).toHaveLength(linkCount() - portal.length)
    expect(within(nav).queryByRole('link', { name: /my models|আমার মডেল/i })).toBeNull()
  })

  it('shows the manufacturer portal to the super admin, who acts as a manufacturer there', async () => {
    mocks.me = {
      data: { ...(meWith(ALL_CODES, 'DSCC').data as object), is_super_admin: true },
      isError: false,
    }
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(within(nav).getAllByRole('link')).toHaveLength(linkCount())
  })

  it('never shows the city dashboard to a manufacturer (ADR-X85)', () => {
    const items = (kind: string) =>
      visibleGroups(OFFICER_MENU, () => true, kind).flatMap((g) => g.items.map((i) => i.key))
    expect(items('MANUFACTURER')).not.toContain('dashboard')
    expect(items('DSCC')).toContain('dashboard')
  })

  it('shows only permitted items and hides groups that end up empty', async () => {
    mocks.me = meWith(['page.dashboard', 'page.users'], 'DSCC')
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(
      within(nav)
        .getAllByRole('link')
        .map((a) => a.textContent),
    ).toEqual(['ড্যাশবোর্ড', 'প্রশাসন', 'ব্যবহারকারী'])
    expect(within(nav).getByText('প্রশাসন')).toBeInTheDocument() // group with a visible item
    expect(within(nav).queryByText('নিবন্ধন')).toBeNull() // group without any
  })

  it('gives every menu item the module of its group', () => {
    for (const item of ALL_MENU_ITEMS) expect(MODULES).toContain(item.module)
    for (const group of OFFICER_MENU)
      for (const item of group.items) expect(item.module).toBe(group.key ?? 'reports')
    expect(new Set(OFFICER_MENU.map((g) => g.key)).size).toBe(OFFICER_MENU.length)
  })

  it('shows a role only the modules it has pages in', async () => {
    mocks.me = meWith(['page.police_bookings', 'slot.manage'], 'POLICE')
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(
      within(nav)
        .getAllByRole('link')
        .map((a) => a.textContent),
    ).toEqual(['পুলিশ ফিটনেস', 'পরিদর্শনের বুকিং', 'পরিদর্শনের সময়সূচি'])
  })

  // audit X3 (the human's decision): who reads the settings pages gets the hub, read-only
  it('offers the settings to who may change one and to who only reads the pages', async () => {
    mocks.me = meWith(['page.dashboard', 'page.settings'])
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const settings = ALL_MENU_ITEMS.find((i) => i.key === 'settings')!
    expect(within(nav).getByRole('link', { name: /সেটিংস ও নিয়ম/ })).toBeInTheDocument()
    expect(settings.permission).toEqual(SETTINGS_HUB)
    expect(SETTINGS_ANY).not.toContain('page.settings') // reading is not changing
  })

  // X10.3 audit (X3.5): every DSCC settings group is a master-settings right
  it('counts every settings group as a right that changes a master setting', async () => {
    for (const code of ['settings.dscc.driving', 'settings.dscc.chassis', 'settings.dscc.refund']) {
      expect(SETTINGS_ANY).toContain(code)
      expect(SETTINGS_HUB).toContain(code)
    }
    expect(isSettingsRight('settings.dscc.some_future_group')).toBe(true)
    expect(isSettingsRight('finance.tax_manage')).toBe(true)
    expect(isSettingsRight('page.settings')).toBe(false)
    mocks.me = meWith(['page.dashboard', 'settings.dscc.refund'])
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    expect(within(nav).getByRole('link', { name: /সেটিংস ও নিয়ম/ })).toBeInTheDocument()
  })

  it('closes a module and remembers it', async () => {
    mocks.me = meWith(['page.users'])
    const user = userEvent.setup()
    renderAt('/')
    const nav = await screen.findByRole('navigation')
    const button = within(nav).getByRole('button', { name: /প্রশাসন/ })
    expect(button).toHaveAttribute('aria-expanded', 'true')
    await user.click(button)
    expect(button).toHaveAttribute('aria-expanded', 'false')
    // hidden on a wide screen only: the narrow bar keeps its links
    expect(document.getElementById('menu-administration')).toHaveClass('min-[821px]:hidden')
    expect(JSON.parse(localStorage.getItem('dscc.menu.collapsed') ?? '[]')).toEqual([
      'administration',
    ])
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
