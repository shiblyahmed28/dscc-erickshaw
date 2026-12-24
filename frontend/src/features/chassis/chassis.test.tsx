import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import bn from '@/locales/bn/fleet.json'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { BatteryHistory } from './components/BatteryHistory'
import { ChassisFormDialog } from './components/ChassisFormDialog'
import { ChassisImportDialog } from './components/ChassisImportDialog'
import ChassisDetailPage from './pages/ChassisDetailPage'
import { ChassisStatusChip } from './components/ChassisStatusChip'
import ChassisListPage from './pages/ChassisListPage'
import type { Chassis, VehicleBattery } from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({
  apiFetch: mocks.apiFetch,
  apiUrl: (p: string) => p,
  getAuthToken: () => Promise.resolve(null),
}))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

const chassis = (over: Partial<Chassis> = {}): Chassis =>
  ({
    id: 'c1',
    manufacturer: 'm1',
    manufacturer_name_bn: 'একমি',
    manufacturer_name_en: 'Acme',
    manufacturer_code: 'ACME',
    chassis_no: 'CH0001',
    motor_no: 'MT0001',
    chassis_no_raw: 'CH-0001',
    motor_no_raw: 'MT-0001',
    model: 'Rider',
    manufacture_year: 2026,
    colour: 'Green',
    seat_capacity: 3,
    body_type: '',
    length_mm: null,
    width_mm: null,
    height_mm: null,
    status: 'AVAILABLE',
    blocked_reason: '',
    reserved_by_application_id: null,
    used_by_vehicle: null,
    import_batch: null,
    remarks: '',
    controller_no: 'CT0001',
    speedometer_no: 'SP0001',
    frozen: false,
    frozen_at: null,
    freeze_reason: '',
    sales: [],
    locked: false,
    battery: null,
    photos: [],
    created_at: '2026-11-24T10:00:00Z',
    updated_at: '2026-11-24T10:00:00Z',
    ...over,
  }) as Chassis

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('ChassisListPage', () => {
  beforeEach(() => {
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.startsWith('/fleet/manufacturers/')) return Promise.resolve([])
      return Promise.resolve({
        count: 2,
        results: [
          chassis(),
          chassis({ id: 'c2', chassis_no: 'CH0002', motor_no: 'MT0002', status: 'BLOCKED' }),
        ],
      })
    })
  })

  it('lists records with a status word on each and links to the detail page', async () => {
    as(['chassis.view'])
    renderWithProviders(<ChassisListPage />)
    const link = await screen.findByRole('link', { name: 'CH0001' })
    expect(link).toHaveAttribute('href', '/settings/chassis/c1')
    const table = within(screen.getByRole('table'))
    expect(table.getByText(bn.chassis.status.AVAILABLE)).toBeInTheDocument()
    expect(table.getByText(bn.chassis.status.BLOCKED)).toBeInTheDocument()
  })

  it('offers add and import only to those who may manage and import', async () => {
    as(['chassis.view'])
    const { unmount } = renderWithProviders(<ChassisListPage />)
    await screen.findByRole('link', { name: 'CH0001' })
    expect(screen.queryByRole('button', { name: bn.chassis.add })).toBeNull()
    expect(screen.queryByRole('button', { name: bn.chassis.import.open })).toBeNull()
    unmount()
    as(['chassis.view', 'chassis.manage', 'chassis.import'])
    renderWithProviders(<ChassisListPage />)
    expect(await screen.findByRole('button', { name: bn.chassis.add })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: bn.chassis.import.open })).toBeInTheDocument()
  })

  it('sends the search as the q filter', async () => {
    as(['chassis.view'])
    renderWithProviders(<ChassisListPage />)
    await screen.findByRole('link', { name: 'CH0001' })
    await userEvent.type(screen.getByLabelText(bn.chassis.search), 'ab 12')
    await userEvent.click(screen.getByRole('button', { name: bn.vehicles.searchButton }))
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls.some(([u]) => String(u).includes('q=ab+12'))).toBe(true),
    )
  })
})

describe('ChassisImportDialog', () => {
  const file = new File(['x'], 'list.xlsx')

  it('applies only after a dry run without errors', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { body?: FormData }) => {
      if (url.includes('/batches/')) return Promise.resolve([])
      const dry = init?.body?.get('dry_run') === 'true'
      return Promise.resolve({
        rows: 2,
        create: 2,
        errors: [],
        new_manufacturers: [],
        batch_id: dry ? null : 'b1',
      })
    })
    renderWithProviders(<ChassisImportDialog onClose={() => {}} />)
    const apply = screen.getByRole('button', { name: bn.chassis.import.apply })
    expect(apply).toBeDisabled()
    await userEvent.upload(screen.getByLabelText(bn.chassis.import.file), file)
    await userEvent.click(screen.getByRole('button', { name: bn.chassis.import.dryRun }))
    await waitFor(() => expect(apply).toBeEnabled())
    await userEvent.click(apply)
    await waitFor(() => expect(apply).toBeDisabled()) // a batch exists now: no second apply
    const calls = mocks.apiFetch.mock.calls.filter(([u]) => String(u).endsWith('/import/'))
    expect(calls.map(([, i]) => i.body.get('dry_run'))).toEqual(['true', 'false'])
  })

  it('lists row errors and keeps apply disabled', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(
        url.includes('/batches/')
          ? []
          : {
              rows: 2,
              create: 1,
              errors: [{ row: 3, problems: ['chassis_no: already recorded'] }],
              new_manufacturers: [],
              batch_id: null,
            },
      ),
    )
    renderWithProviders(<ChassisImportDialog onClose={() => {}} />)
    await userEvent.upload(screen.getByLabelText(bn.chassis.import.file), file)
    await userEvent.click(screen.getByRole('button', { name: bn.chassis.import.dryRun }))
    expect(await screen.findByText(/chassis_no: already recorded/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: bn.chassis.import.apply })).toBeDisabled()
  })

  it('rolls an applied batch back', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(
        url.endsWith('/batches/')
          ? [
              {
                id: 'b9',
                file_name: 'old.xlsx',
                rows: 5,
                created_count: 5,
                status: 'APPLIED',
                created_at: '2026-11-24T10:00:00Z',
                rolled_back_at: null,
              },
            ]
          : {},
      ),
    )
    renderWithProviders(<ChassisImportDialog onClose={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: bn.chassis.import.rollback }))
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some(([u]) => String(u).endsWith('/batches/b9/rollback/')),
      ).toBe(true),
    )
  })
})

describe('BatteryHistory', () => {
  const rows: VehicleBattery[] = [
    {
      id: 'r2',
      installed_on: '2026-10-01',
      removed_on: null,
      reason: 'battery dead',
      is_current: true,
      battery: { id: 'b2', type: 'LITHIUM_ION', count: 1, brand: 'Li Co' },
    },
    {
      id: 'r1',
      installed_on: '2026-01-01',
      removed_on: '2026-10-01',
      reason: '',
      is_current: false,
      battery: { id: 'b1', type: 'LEAD_ACID', count: 4, brand: '' },
    },
  ] as VehicleBattery[]

  beforeEach(() => {
    mocks.apiFetch.mockResolvedValue(rows)
  })

  it('shows the history with the current set marked', async () => {
    as(['page.vehicles'])
    renderWithProviders(<BatteryHistory vehicleId="v1" />)
    const items = await screen.findAllByTestId('battery-row')
    expect(items).toHaveLength(2)
    expect(within(items[0]!).getByText(bn.battery.current)).toBeInTheDocument()
    expect(within(items[1]!).queryByText(bn.battery.current)).toBeNull()
    expect(screen.queryByRole('button', { name: bn.battery.replace })).toBeNull()
  })

  it('needs a reason before a replacement can be saved, then posts it', async () => {
    as(['page.vehicles', 'vehicle.manage'])
    renderWithProviders(<BatteryHistory vehicleId="v1" />)
    await userEvent.click(await screen.findByRole('button', { name: bn.battery.replace }))
    const save = screen.getByRole('button', { name: bn.battery.replaceSave })
    expect(save).toBeDisabled()
    await userEvent.type(screen.getByLabelText(bn.battery.reason), 'weak cells')
    expect(save).toBeEnabled()
    await userEvent.click(save)
    await waitFor(() => {
      const post = mocks.apiFetch.mock.calls.find(([u]) => String(u).endsWith('/replace-battery/'))
      expect(post?.[1].method).toBe('POST')
      expect(post?.[1].body).toMatchObject({ reason: 'weak cells', type: 'LITHIUM_ION', count: 1 })
    })
  })
})

describe('ChassisFormDialog', () => {
  it('adds a chassis without a battery record when no battery detail was typed', async () => {
    as(['chassis.view', 'chassis.manage'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url.startsWith('/fleet/manufacturers/'))
        return Promise.resolve([
          { id: 'm1', name_bn: 'একমি', name_en: 'Acme', is_active: true, code: 'ACME' },
        ])
      return Promise.resolve(init?.method === 'POST' ? chassis() : [])
    })
    renderWithProviders(<ChassisFormDialog onClose={() => {}} />)
    const save = screen.getByRole('button', { name: bn.masters.save })
    expect(save).toBeDisabled() // manufacturer and both numbers are needed
    expect(screen.getByRole('status')).toHaveTextContent(bn.chassis.requiredHint)
    await screen.findByRole('option', { name: 'একমি' })
    await userEvent.selectOptions(screen.getByLabelText(new RegExp(bn.chassis.manufacturer)), 'm1')
    await userEvent.type(screen.getByLabelText(new RegExp(bn.chassis.chassisNo)), 'ch-1')
    await userEvent.type(screen.getByLabelText(new RegExp(bn.chassis.motorNo)), 'mt-1')
    await userEvent.click(save)
    await waitFor(() => {
      const post = mocks.apiFetch.mock.calls.find(([, i]) => i?.method === 'POST')
      expect(post?.[0]).toBe('/fleet/chassis/')
      expect(post?.[1].body).toMatchObject({
        manufacturer: 'm1',
        chassis_no: 'ch-1',
        motor_no: 'mt-1',
        battery: null,
      })
      expect(post?.[1].body).not.toHaveProperty('seat_capacity') // empty means the DSCC default
    })
  })

  it('names the field the server refuses (B-050)', async () => {
    as(['chassis.view', 'chassis.manage'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      init?.method === 'PATCH'
        ? Promise.reject(
            new ApiError({
              status: 400,
              type: 'validation',
              code: 'validation',
              messageBn: 'প্রদত্ত তথ্য সঠিক নয়।',
              messageEn: 'The submitted data is invalid.',
              errors: { seat_capacity: ['at most 4'] },
              requestId: 'r1',
            }),
          )
        : Promise.resolve([]),
    )
    renderWithProviders(<ChassisFormDialog chassis={chassis()} onClose={() => {}} />)
    await userEvent.click(screen.getByRole('button', { name: bn.masters.save }))
    expect(await screen.findByRole('alert')).toHaveTextContent(`${bn.chassis.seats}: at most 4`)
  })

  it('lets a used chassis change its remarks only', async () => {
    as(['chassis.view', 'chassis.manage'])
    mocks.apiFetch.mockResolvedValue([])
    renderWithProviders(
      <ChassisFormDialog chassis={chassis({ status: 'USED', locked: true })} onClose={() => {}} />,
    )
    expect(screen.getByLabelText(new RegExp(bn.chassis.motorNo))).toBeDisabled()
    expect(screen.getByLabelText(bn.chassis.remarks)).toBeEnabled()
    await userEvent.type(screen.getByLabelText(bn.chassis.remarks), 'sold')
    await userEvent.click(screen.getByRole('button', { name: bn.masters.save }))
    await waitFor(() => {
      const patch = mocks.apiFetch.mock.calls.find(([, i]) => i?.method === 'PATCH')
      expect(patch?.[1].body).toEqual({ remarks: 'sold' })
    })
  })
})

describe('A frozen chassis (X5.4)', () => {
  it('is not shown as available in the list (X11, I-60)', () => {
    renderWithProviders(<ChassisStatusChip status="AVAILABLE" frozen />)
    expect(screen.getByText(/^(স্থগিত|Frozen)$/)).toBeInTheDocument()
  })

  const show = () => {
    mocks.apiFetch.mockResolvedValue(
      chassis({
        frozen: true,
        frozen_at: '2026-12-02T10:00:00Z',
        freeze_reason: 'FAILED_ATTEMPTS',
      }),
    )
    renderWithProviders(
      <Routes>
        <Route path="/settings/chassis/:id" element={<ChassisDetailPage />} />
      </Routes>,
      { route: '/settings/chassis/c1' },
    )
  }

  it('is unfrozen with a reason', async () => {
    as(['chassis.view', 'chassis.unfreeze'])
    show()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      bn.chassis.freezeReason.FAILED_ATTEMPTS,
    )
    await userEvent.click(screen.getByRole('button', { name: bn.chassis.unfreeze }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.type(
      within(dialog).getByLabelText(common.confirm.reasonLabel),
      'the buyer mistyped',
    )
    await userEvent.click(within(dialog).getByRole('button', { name: bn.chassis.unfreeze }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/chassis/c1/unfreeze/', {
        method: 'POST',
        body: { reason: 'the buyer mistyped' },
      }),
    )
  })

  it('shows the freeze but no unfreeze button without the permission', async () => {
    as(['chassis.view', 'chassis.manage'])
    show()
    await screen.findByRole('alert')
    expect(screen.queryByRole('button', { name: bn.chassis.unfreeze })).not.toBeInTheDocument()
  })
})
