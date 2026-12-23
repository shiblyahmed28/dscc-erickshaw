import { screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ALL_MENU_ITEMS } from '@/apps/officer/menu'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import ManufacturerProductionPage from './pages/ManufacturerProductionPage'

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

const production = {
  rows: [
    {
      manufacturer_id: 'm-1',
      manufacturer_code: 'PADMA',
      manufacturer_name_bn: 'পদ্মা লিমিটেড',
      manufacturer_name_en: 'Padma Limited',
      model_id: 'mod-1',
      model_name: 'পদ্মা বাহন ২',
      model_status: 'APPROVED',
      licence_no: 'LIC-2026-0001',
      licence_status: 'ACTIVE',
      valid_until: '2027-01-31',
      quota_total: 50,
      quota_used: 12,
      quota_remaining: 38,
      chassis_created: 14,
      chassis_approved: 9,
      chassis_sold: 4,
      chassis_registered: 2,
      chassis_frozen: 1,
    },
  ],
  totals: {
    quota_total: 50,
    quota_used: 12,
    quota_remaining: 38,
    chassis_created: 14,
    chassis_approved: 9,
    chassis_sold: 4,
    chassis_registered: 2,
    chassis_frozen: 1,
  },
}

const registrations = {
  rows: [
    {
      chassis_no: 'CH-A1',
      manufacturer: 'Padma Limited',
      model_name: 'পদ্মা বাহন ২',
      approval_status: 'APPROVED',
      status: 'USED',
      frozen: false,
      sale_date: '2026-06-01',
      buyer_nid: '9991234567',
      registration_no: 'DSCC-RG-2026-000001',
      owner_name: 'RAHIMA KHATUN',
      owner_nid: '9997654321',
      zone: 'Z1',
      ward: 'W-01',
    },
  ],
  totals: { row_count: 1 },
}

beforeEach(() => {
  mocks.me = {
    data: {
      id: 'report-user',
      permissions: ['page.reports', 'report.operations'],
      scopes: {},
      all_scope_codes: ['page.reports', 'report.operations'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path === '/reports/fixed/manufacturer-production/') return Promise.resolve(production)
    if (path === '/reports/fixed/chassis-registrations/') return Promise.resolve(registrations)
    return Promise.resolve([])
  })
})

describe('ManufacturerProductionPage', () => {
  it('shows the quota and the chassis counts of every row', async () => {
    renderWithProviders(<ManufacturerProductionPage />)

    expect((await screen.findAllByText('পদ্মা বাহন ২')).length).toBeGreaterThan(0)
    expect(screen.getByText('LIC-2026-0001')).toBeInTheDocument()
    // the totals tiles carry the same numbers as the row
    expect(screen.getAllByText('38').length).toBeGreaterThan(0)
    expect(screen.getAllByText('14').length).toBeGreaterThan(0)
  })

  it('shows the model status apart from the licence status', async () => {
    renderWithProviders(<ManufacturerProductionPage />)

    // a withdrawn model and an active licence are two different things
    expect(await screen.findByText(/^(অনুমোদিত|Approved)$/)).toBeInTheDocument()
    // B-042: the status's name, not its stored code
    expect(screen.getByText(/^(চালু|Active)$/)).toBeInTheDocument()
  })

  it('shows which registration number went to which chassis', async () => {
    renderWithProviders(<ManufacturerProductionPage />)

    expect(await screen.findByText('CH-A1')).toBeInTheDocument()
    expect(screen.getByText('DSCC-RG-2026-000001')).toBeInTheDocument()
    expect(screen.getByText('RAHIMA KHATUN')).toBeInTheDocument()
  })

  it('asks the backend for both reports', async () => {
    renderWithProviders(<ManufacturerProductionPage />)

    await waitFor(() => {
      expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/fixed/manufacturer-production/')
      expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/fixed/chassis-registrations/')
    })
  })

  it('shows an empty table when there are no rows', async () => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/reports/fixed/manufacturer-production/')
        return Promise.resolve({ rows: [], totals: production.totals })
      if (path === '/reports/fixed/chassis-registrations/')
        return Promise.resolve({ rows: [], totals: { row_count: 0 } })
      return Promise.resolve([])
    })
    renderWithProviders(<ManufacturerProductionPage />)

    expect(await screen.findAllByText(common.reports.noRows)).toHaveLength(2)
  })
})

describe('the menu entry', () => {
  it('is shown to DSCC staff and to a manufacturer, but to nobody else', () => {
    const item = ALL_MENU_ITEMS.find((i) => i.key === 'manufacturerProduction')
    expect(item).toBeDefined()
    // any one of the two rights is enough (the manufacturer holds no operations permission)
    expect(item?.permission).toEqual(['report.operations', 'page.manufacturer'])

    const has = (codes: string[]) => (code: string) => codes.includes(code)
    const itemVisibleFor = (codes: string[]) => {
      const list = Array.isArray(item?.permission) ? item?.permission : [item?.permission ?? '']
      return list.some(has(codes))
    }
    expect(itemVisibleFor(['report.operations'])).toBe(true)
    expect(itemVisibleFor(['page.manufacturer'])).toBe(true)
    expect(itemVisibleFor(['chassis.view'])).toBe(false)
  })
})
