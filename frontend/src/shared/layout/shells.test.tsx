import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { AuthContext } from 'react-oidc-context'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { OFFICER_MENU } from '@/apps/officer/menu'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { UiStyleContext } from '@/shared/style/context'
import { FALLBACK_APPEARANCE, type UiStyle } from '@/shared/style/styles'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'
import { CitizenLayout } from './CitizenLayout'
import { CITIZEN_NAV } from './citizenNav'
import { OfficerLayout } from './OfficerLayout'
import { visibleGroups } from './menuFilter'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: vi.fn().mockRejectedValue(new Error('no network in this test')),
}))

const ALL_CODES = OFFICER_MENU.flatMap((g) => g.items.flatMap((i) => [i.permission].flat()))
const FEW_CODES = ['page.dashboard', 'page.applications', 'page.map']
const meWith = (permissions: string[], kind = 'DSCC') => ({
  data: { permissions, scopes: {}, all_scope_codes: permissions, organisation: { kind } },
  isError: false,
})
const STYLES: UiStyle[] = ['classic', 'nothi', 'poth']

const officerRoutes: RouteObject[] = [
  {
    path: '/',
    element: <OfficerLayout />,
    children: [
      { index: true, element: <p>dashboard page</p>, handle: { titleKey: 'nav:item.dashboard' } },
      {
        path: 'applications',
        element: <p>applications page</p>,
        handle: { titleKey: 'nav:item.applications' },
      },
      { path: 'modules/:code', element: <p>module page</p> },
      { path: 'enforcement/new', element: <p>file a case</p> },
      { path: 'enforcement/:id', element: <p>one case</p> },
    ],
  },
]

function renderAs(style: UiStyle, routes: RouteObject[], path = '/', signedIn = false) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const value = {
    style,
    appearance: FALLBACK_APPEARANCE,
    choice: null,
    choose: () => {},
    adopt: () => {},
  }
  const auth = signedIn
    ? ({
        isAuthenticated: true,
        user: { profile: { email: 'a@b.test' } },
        signoutRedirect: vi.fn(),
      } as never)
    : undefined
  const result = render(
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={createQueryClient()}>
          <AuthContext.Provider value={auth}>
            <UiStyleContext.Provider value={value}>
              <RouterProvider router={router} />
            </UiStyleContext.Provider>
          </AuthContext.Provider>
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>,
  )
  return { router, ...result }
}

const menuPaths = (codes: string[]) =>
  visibleGroups(OFFICER_MENU, (c) => codes.includes(c), 'DSCC', false)
    .flatMap((g) => g.items.map((i) => i.path))
    .sort()

/** The paths of the menu's own pages that a rendered shell links to. */
function linkedMenuPaths(root: HTMLElement): string[] {
  const own = new Set(OFFICER_MENU.flatMap((g) => g.items.map((i) => i.path)))
  const found = new Set<string>()
  for (const a of within(root).queryAllByRole('link')) {
    const href = a.getAttribute('href')
    if (href && own.has(href)) found.add(href)
  }
  return [...found].sort()
}

beforeEach(async () => {
  localStorage.clear()
  await i18n.changeLanguage('en')
  mocks.me = meWith(ALL_CODES)
})

describe('the officer frame in each style', () => {
  it.each(STYLES)('%s renders its own frame with the page title', async (style) => {
    renderAs(style, officerRoutes)
    expect(await screen.findByText('dashboard page')).toBeInTheDocument()
    const frames = { classic: null, nothi: 'nothi-rail', poth: 'poth-bar' } as const
    const frame = frames[style]
    if (frame) expect(document.querySelector(`[data-shell='${frame}']`)).not.toBeNull()
    else expect(document.querySelector('[data-shell]')).toBeNull()
    expect(screen.getAllByRole('heading', { level: 1 })[0]).toHaveTextContent('Dashboard')
  })

  it.each([
    ['everything', ALL_CODES],
    ['a few pages', FEW_CODES],
  ])('shows the same menu items for %s in all three styles', async (_name, codes) => {
    const expected = menuPaths(codes)
    expect(expected.length).toBeGreaterThan(2)
    for (const style of STYLES) {
      mocks.me = meWith(codes)
      const view = renderAs(style, officerRoutes)
      await screen.findByText('dashboard page')
      if (style === 'poth') {
        // the poth bar shows the modules; the whole list is in its drawer
        await userEvent.click(screen.getByRole('button', { name: 'Open the menu' }))
        const drawer = await screen.findByRole('dialog')
        expect(linkedMenuPaths(drawer)).toEqual(expected)
      } else {
        expect(linkedMenuPaths(document.body)).toEqual(expected)
      }
      view.unmount()
    }
  })

  it.each(STYLES)('%s marks one page as the current one', async (style) => {
    // /enforcement/new lies under /enforcement, and both are pages of the menu
    const marked = () =>
      [...document.querySelectorAll("a[aria-current='page']")]
        .map((a) => a.getAttribute('href'))
        .filter((href) => href?.startsWith('/enforcement'))
    const own = renderAs(style, officerRoutes, '/enforcement/new')
    await screen.findByText('file a case')
    expect(marked()).toEqual(['/enforcement/new'])
    own.unmount()
    // a page that is not in the menu itself belongs to the list above it
    renderAs(style, officerRoutes, '/enforcement/0b6f')
    await screen.findByText('one case')
    expect(marked()).toEqual(['/enforcement'])
  })

  it('poth: the pages of the active module are the sub-header tabs', async () => {
    renderAs('poth', officerRoutes, '/applications')
    await screen.findByText('applications page')
    const registration = OFFICER_MENU.find((g) => g.key === 'registration')
    const tabs = document.querySelectorAll("[data-slot='page-tab']")
    expect(tabs.length).toBe(registration?.items.length)
    expect(
      document.querySelector("[data-slot='module-tab'][data-current='true']"),
    ).toHaveTextContent('Registration')
  })

  it('nothi: the top bar carries the Bangla and the English date', async () => {
    renderAs('nothi', officerRoutes)
    await screen.findByText('dashboard page')
    const date = document.querySelector("[data-slot='date']")
    expect(date?.textContent).toMatch(/\d+ [A-Za-z]+ 14\d\d/) // the Bangla date (English digits in en)
    expect(date?.textContent).toMatch(/\d+ [A-Za-z]+ 20\d\d/) // and the English one
  })
})

describe('the command palette', () => {
  it.each(['poth', 'nothi'] as const)(
    '%s: Ctrl+K, type a page name, arrow, Enter',
    async (style) => {
      const { router } = renderAs(style, officerRoutes)
      await screen.findByText('dashboard page')
      await userEvent.keyboard('{Control>}k{/Control}')
      const box = await screen.findByRole('combobox')
      expect(box).toHaveFocus()
      await userEvent.type(box, 'Applica')
      const option = await screen.findByRole('option', { name: /Applications/ })
      expect(option).toHaveAttribute('aria-selected', 'true')
      await userEvent.keyboard('{Enter}')
      await waitFor(() => expect(router.state.location.pathname).toBe('/applications'))
      expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
    },
  )

  it('classic: the palette still finds no menu pages (unchanged)', async () => {
    renderAs('classic', officerRoutes)
    await screen.findByText('dashboard page')
    await userEvent.keyboard('{Control>}k{/Control}')
    await userEvent.type(await screen.findByRole('combobox'), 'Applica')
    expect(screen.queryByRole('option')).not.toBeInTheDocument()
  })
})

describe('the drawers', () => {
  it.each(['poth', 'nothi'] as const)(
    '%s: opens, traps focus, closes with Escape',
    async (style) => {
      renderAs(style, officerRoutes)
      await screen.findByText('dashboard page')
      const opener = screen.getByRole('button', { name: 'Open the menu' })
      await userEvent.click(opener)
      const drawer = await screen.findByRole('dialog')
      expect(drawer).toContainElement(document.activeElement as HTMLElement)
      // Tab never leaves the drawer
      for (let i = 0; i < 6; i++) {
        await userEvent.tab()
        expect(drawer).toContainElement(document.activeElement as HTMLElement)
      }
      await userEvent.keyboard('{Escape}')
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(opener).toHaveFocus()
    },
  )

  it('closes when a page is chosen', async () => {
    const { router } = renderAs('poth', officerRoutes)
    await screen.findByText('dashboard page')
    await userEvent.click(screen.getByRole('button', { name: 'Open the menu' }))
    const drawer = await screen.findByRole('dialog')
    await userEvent.click(within(drawer).getByRole('link', { name: 'Applications' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/applications'))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})

describe('the citizen frame', () => {
  const citizenRoutes: RouteObject[] = [
    {
      path: '/',
      element: <CitizenLayout />,
      children: [
        { index: true, element: <p>landing</p> },
        { path: 'home', element: <p>citizen home</p> },
      ],
    },
  ]

  it('poth: pill navigation and a bottom tab bar of five for a signed-in citizen', async () => {
    renderAs('poth', citizenRoutes, '/home', true)
    await screen.findByText('citizen home')
    const pills = document.querySelectorAll("[data-slot='pill']")
    expect(pills.length).toBe(CITIZEN_NAV.length)
    const tabs = document.querySelectorAll("[data-slot='tab']")
    expect(tabs.length).toBe(5)
    expect(document.querySelector("[data-slot='tab'][aria-current='page']")).toHaveTextContent(
      'Home',
    )
  })

  it('nothi: a ruled line of text links', async () => {
    renderAs('nothi', citizenRoutes, '/home', true)
    await screen.findByText('citizen home')
    expect(document.querySelectorAll("[data-shell='nothi-citizen-tabs'] a").length).toBe(
      CITIZEN_NAV.length,
    )
  })

  it.each(['poth', 'nothi'] as const)(
    '%s: a visitor not signed in sees no links',
    async (style) => {
      renderAs(style, citizenRoutes, '/')
      await screen.findByText('landing')
      expect(
        document.querySelector("[data-slot='pill'], [data-slot='tab'], [data-slot='page-tab']"),
      ).toBeNull()
    },
  )

  it('classic: the old bar, no navigation', async () => {
    renderAs('classic', citizenRoutes, '/home', true)
    await screen.findByText('citizen home')
    expect(document.querySelector('[data-shell]')).toBeNull()
    await act(async () => {})
  })
})
