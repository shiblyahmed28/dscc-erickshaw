import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import ReportBuilderPage from './pages/ReportBuilderPage'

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
          period: { period: 'today' },
        },
      }),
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
