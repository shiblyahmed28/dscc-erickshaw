import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import ReportBuilderPage from './pages/ReportBuilderPage'
import ReportsPage from './pages/ReportsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

beforeEach(() => {
  mocks.me = {
    data: {
      id: 'report-user',
      permissions: ['page.dashboard', 'page.reports'],
      scopes: {},
      all_scope_codes: ['page.dashboard', 'page.reports'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
    if (path === '/reports/datasets/') {
      return Promise.resolve([
        {
          id: 'APPLICATIONS',
          label_bn: 'আবেদন',
          label_en: 'Applications',
          columns: [
            { id: 'application_no', label_bn: 'আবেদন নম্বর', label_en: 'Application no.' },
            { id: 'state', label_bn: 'অবস্থা', label_en: 'State' },
          ],
        },
      ])
    }
    if (path === '/geo/op-zones/') {
      return Promise.resolve([{ id: 'z-1', code: 'Z1', name_bn: 'গ', name_en: 'GA' }])
    }
    if (path === '/reports/saved/' && init?.method === 'POST') {
      return Promise.resolve({ id: 'saved-report' })
    }
    if (path === '/reports/saved/with-capacity/') {
      return Promise.resolve({
        id: 'with-capacity',
        name_bn: 'আবেদন',
        name_en: 'Applications',
        dataset: 'APPLICATIONS',
        columns: ['application_no'],
        filters: { capacity: '4' },
        period: { period: 'today' },
        is_shared: false,
        created_by: 'report-user',
      })
    }
    if (path === '/reports/exports/e1/') {
      return Promise.resolve({
        id: 'e1',
        definition_id: 'with-capacity',
        format: 'PDF',
        status: 'EXPIRED',
        expires_at: '2026-11-30T10:00:00+06:00',
        error: '',
        error_bn: '',
        error_en: '',
      })
    }
    return Promise.resolve([])
  })
})

describe('ReportBuilderPage', () => {
  it('creates a saved report with the selected dataset and columns', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ReportBuilderPage newReport />)

    await user.type(await screen.findByLabelText(common.reports.nameBn), 'আবেদন প্রতিবেদন')
    await user.type(screen.getByLabelText(common.reports.nameEn), 'Applications report')
    await user.click(screen.getByRole('button', { name: common.reports.save }))

    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/saved/', {
        method: 'POST',
        body: {
          name_bn: 'আবেদন প্রতিবেদন',
          name_en: 'Applications report',
          dataset: 'APPLICATIONS',
          columns: ['application_no', 'state'],
          filters: {},
          period: { period: 'all' },
        },
      }),
    )
  })

  it('saves the chosen zones as ids', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ReportBuilderPage newReport />)
    await user.type(await screen.findByLabelText(common.reports.nameBn), 'অঞ্চল')
    await user.type(screen.getByLabelText(common.reports.nameEn), 'Zone report')
    const zones = screen.getByLabelText(common.reports.zones)
    await user.selectOptions(zones, await screen.findByRole('option', { name: 'Z1 · গ' }))
    await user.click(screen.getByRole('button', { name: common.reports.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/reports/saved/',
        expect.objectContaining({
          body: expect.objectContaining({ filters: { op_zone: 'z-1' } }),
        }),
      ),
    )
  })

  it('keeps a saved capacity filter when the report is edited', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/reports/:id" element={<ReportBuilderPage />} />
      </Routes>,
      { route: '/reports/with-capacity' },
    )
    expect(await screen.findByLabelText(common.reports.capacity)).toHaveValue('4')
  })
})

describe('ReportsPage', () => {
  it('opens the export named in the notification link and can make it again', async () => {
    mocks.me.data = {
      ...(mocks.me.data as object),
      permissions: ['page.reports', 'report.export'],
      all_scope_codes: ['page.reports', 'report.export'],
    }
    const user = userEvent.setup()
    renderWithProviders(<ReportsPage />, { route: '/reports?export=e1' })
    await user.click(await screen.findByRole('button', { name: common.reports.exportAgain }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/exports/', {
        method: 'POST',
        body: { definition_id: 'with-capacity', format: 'PDF' },
      }),
    )
  })
  it('shows the forms-outside-the-system link to DSCC staff only (B-020: the API answers police with 403)', async () => {
    const perms = ['page.reports', 'report.operations']
    for (const [kind, shown] of [
      ['POLICE', false],
      ['DSCC', true],
    ] as const) {
      mocks.me.data = {
        ...(mocks.me.data as object),
        permissions: perms,
        all_scope_codes: perms,
        organisation: { kind },
      }
      const { unmount } = renderWithProviders(<ReportsPage />)
      // wait for the page to ask for its catalogue before looking for the link
      await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
      if (shown) {
        expect(await screen.findByRole('link', { name: common.reports.outsideForms })).toBeVisible()
      } else {
        await new Promise((r) => setTimeout(r, 50))
        expect(screen.queryByRole('link', { name: common.reports.outsideForms })).toBeNull()
      }
      unmount()
    }
  })
})
