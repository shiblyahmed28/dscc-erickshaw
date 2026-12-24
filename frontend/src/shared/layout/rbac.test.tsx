import { render, screen, within } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { OFFICER_MENU } from '@/apps/officer/menu'
import { routes } from '@/apps/officer/routes'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { itemVisible } from '@/shared/layout/menuFilter'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'

// X10.1: what each role sees in the menu, where it lands, and that a direct link to a page it may
// not open shows the 403 page. The permission sets are samples of the seeded default roles
// (backend `iam/registry.py`; the backend matrix test checks the roles themselves).
const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  // the pages behind the routes may load data; an empty answer is enough for the menu tests
  apiFetch: vi.fn(() => new Promise(() => {})),
}))

const BASE = ['page.dashboard', 'file.upload', 'staff.edit_own_profile', 'document.view']
const ROLES: Record<string, { kind: string; permissions: string[] }> = {
  officer: {
    kind: 'DSCC',
    permissions: [
      ...BASE,
      'page.zone_dashboard',
      'page.map',
      'page.applications',
      'page.approvals',
      'page.vehicles',
      'page.owners',
      'page.drivers',
      'page.garages',
      'page.chassis_review',
      'page.appointments',
      'page.checklists',
      'page.enforcement',
      'page.reports',
      'page.revenue',
    ],
  },
  data_entry_operator: {
    kind: 'DSCC',
    permissions: [
      ...BASE,
      'page.vehicles',
      'page.applications',
      'page.owners',
      'page.drivers',
      'page.revenue',
      'page.citizen_accounts',
    ],
  },
  police_inspector: {
    kind: 'POLICE',
    permissions: [
      ...BASE,
      'page.map',
      'page.fitness',
      'page.police_bookings',
      'page.police_dashboard',
      'page.enforcement',
      'page.approvals',
      'page.vehicles',
      'page.reports',
    ],
  },
  // the prompt's custom role: only the driving licence pages, no dashboard
  driving_desk: {
    kind: 'DSCC',
    permissions: ['page.applications', 'page.licences', 'staff.edit_own_profile'],
  },
}

const meAs = (code: string) => {
  const role = ROLES[code]!
  return {
    data: {
      permissions: role.permissions,
      scopes: {},
      all_scope_codes: role.permissions,
      organisation: { kind: role.kind },
    },
    isError: false,
  }
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={createQueryClient()}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>,
  )
  return router
}

async function menuHrefs(): Promise<string[]> {
  const nav = await screen.findByRole('navigation')
  return within(nav)
    .getAllByRole('link')
    .map((a) => a.getAttribute('href') ?? '')
}

beforeEach(() => localStorage.clear())

describe('RBAC in the officer portal (X10.1)', () => {
  it('an officer sees the registration work and no administration, police or manufacturer pages', async () => {
    mocks.me = meAs('officer')
    renderAt('/')
    const hrefs = await menuHrefs()
    expect(hrefs).toEqual(expect.arrayContaining(['/', '/applications', '/approvals', '/owners']))
    for (const forbidden of ['/users', '/roles', '/admin/audit', '/police/dashboard'])
      expect(hrefs).not.toContain(forbidden)
    expect(hrefs.some((h) => h.startsWith('/manufacturer/'))).toBe(false)
  })

  it('an operator sees the counter pages but not the approvals', async () => {
    mocks.me = meAs('data_entry_operator')
    renderAt('/')
    const hrefs = await menuHrefs()
    expect(hrefs).toEqual(expect.arrayContaining(['/applications', '/owners', '/revenue']))
    expect(hrefs).not.toContain('/approvals')
    expect(hrefs).not.toContain('/users')
  })

  it('a police inspector sees the police pages and not the DSCC applications', async () => {
    mocks.me = meAs('police_inspector')
    renderAt('/')
    const hrefs = await menuHrefs()
    expect(hrefs).toContain('/police/dashboard')
    expect(hrefs).not.toContain('/applications')
    expect(hrefs).not.toContain('/users')
  })

  it('a role without the dashboard never sees it and lands on its first allowed page', async () => {
    mocks.me = meAs('driving_desk')
    const router = renderAt('/')
    const hrefs = await menuHrefs()
    expect(hrefs).not.toContain('/')
    expect(hrefs).toContain('/applications')
    await vi.waitFor(() => expect(router.state.location.pathname).toBe('/applications'))
  })

  it('a direct link to a page the role may not open shows the 403 page', async () => {
    mocks.me = meAs('driving_desk')
    renderAt('/manufacturer/models')
    expect(await screen.findByText('403')).toBeInTheDocument()
  })

  it('a user with no page at all gets the 403 page at home', async () => {
    mocks.me = {
      data: { permissions: [], scopes: {}, all_scope_codes: [], organisation: { kind: 'DSCC' } },
      isError: false,
    }
    renderAt('/')
    expect(await screen.findByText('403')).toBeInTheDocument()
  })
})

it('hides the chassis review queue from someone who may only read chassis', () => {
  const item = OFFICER_MENU.flatMap((g) => g.items).find((i) => i.key === 'chassisReview')!
  const holds = (codes: string[]) => (code: string) => codes.includes(code)
  expect(itemVisible(item, holds(['page.chassis_review', 'chassis.view']))).toBe(false)
  expect(itemVisible(item, holds(['page.chassis_review', 'chassis.approve']))).toBe(true)
})
