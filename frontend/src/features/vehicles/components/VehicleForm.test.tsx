import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { VehicleForm } from './VehicleForm'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ZONES = [
  { id: 'z3', code: 'Z3', name_bn: 'অঞ্চল গ', name_en: 'Zone GA', colour_hex: '#7B4BC4' },
]
const MODELS = [
  {
    id: 'm4',
    manufacturer: 'mk',
    manufacturer_name_bn: 'নমুনা মোটরস',
    manufacturer_name_en: 'Sample Motors',
    model_name: 'SM-4P',
    passenger_capacity: 4,
    status: 'APPROVED',
  },
]
const DUP = {
  field: 'chassis',
  vehicle_id: 'v-9',
  status: 'DRAFT',
  owner_name_bn: 'করিম আলী',
  owner_name_en: 'KARIM ALI',
  owner_nid_masked: '•••••• 4567',
}

function setup(over: { mode?: 'create' | 'edit'; initial?: never; onSubmit?: () => void } = {}) {
  mocks.me = {
    data: {
      permissions: ['vehicle.manage'],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.startsWith('/geo/op-zones/')) return Promise.resolve(ZONES)
    if (url.startsWith('/fleet/models/')) return Promise.resolve(MODELS)
    if (url.startsWith('/fleet/vehicles/check-duplicates/')) {
      return Promise.resolve({ duplicates: url.includes('chassis_no=CH-1') ? [DUP] : [] })
    }
    return Promise.resolve([])
  })
  const onSubmit = over.onSubmit ?? vi.fn()
  renderWithProviders(
    <VehicleForm
      mode={over.mode ?? 'create'}
      {...(over.initial ? { initial: over.initial } : {})}
      submitting={false}
      error={null}
      onSubmit={onSubmit}
      onCancel={() => undefined}
    />,
  )
  return onSubmit
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('VehicleForm', () => {
  it('warns live when the chassis number already exists, with the owner masked and a link', async () => {
    setup()
    await userEvent.type(screen.getByLabelText('চেসিস নম্বর'), 'CH-1')
    const warning = await screen.findByRole('alert', undefined, { timeout: 3000 })
    expect(warning).toHaveTextContent('এই চেসিস নম্বরে আগেই একটি যানবাহন আছে')
    expect(warning).toHaveTextContent('করিম আলী')
    expect(warning).toHaveTextContent('•••••• ৪৫৬৭')
    expect(warning).not.toHaveTextContent('9991')
    expect(screen.getByRole('link', { name: 'খুলুন' })).toHaveAttribute('href', '/vehicles/v-9')
  })

  it('shows no warning for a fresh number', async () => {
    setup()
    await userEvent.type(screen.getByLabelText('চেসিস নম্বর'), 'FRESH-9')
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some((c) => String(c[0]).includes('chassis_no=FRESH-9')),
      ).toBe(true),
    )
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('needs chassis, motor and a capacity before submitting', async () => {
    const onSubmit = setup()
    await userEvent.click(screen.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }))
    expect(screen.getAllByText('এই ঘরটি পূরণ করতে হবে।')).toHaveLength(3)
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('takes the capacity from the approved model and makes it read-only', async () => {
    const onSubmit = setup()
    await screen.findByRole('option', { name: /SM-4P/ })
    await userEvent.type(screen.getByLabelText('চেসিস নম্বর'), 'A1')
    await userEvent.type(screen.getByLabelText('মোটর নম্বর'), 'B1')
    await userEvent.selectOptions(screen.getByLabelText('অনুমোদিত মডেল'), 'm4')
    const capacity = screen.getByLabelText('যাত্রী ধারণক্ষমতা')
    expect(capacity).toBeDisabled()
    expect(capacity).toHaveValue('4')
    expect(screen.getByLabelText('প্রস্তুতকারক (ফরমে যেভাবে লেখা)')).toHaveValue('Sample Motors')
    await userEvent.click(screen.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }))
    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        chassis_no: 'A1',
        motor_no: 'B1',
        model: 'm4',
        passenger_capacity: 4,
      }),
      '',
    )
  })

  it('shows the zone colour next to the select', async () => {
    setup()
    await screen.findByRole('option', { name: /Z3/ })
    await userEvent.selectOptions(screen.getByLabelText('অনুরোধকৃত পরিচালনা অঞ্চল'), 'z3')
    expect(document.querySelector('[style*="rgb(123, 75, 196)"]')).not.toBeNull()
  })
})

const VEHICLE = {
  id: 'v1',
  chassis_no: 'OLD1',
  motor_no: 'M1',
  model: null,
  model_name: '',
  manufacturer_name_text: '',
  passenger_capacity: 4,
  status: 'DRAFT',
  op_zone: null,
  op_zone_code: null,
  colour_hex: null,
  owner_name_bn: '',
  owner_name_en: '',
  created_at: '',
  chassis_no_raw: '',
  motor_no_raw: '',
  controller_no: '',
  body_colour: '',
  manufacture_year: null,
  insurance_policy_no: '',
  battery_type: '',
  battery_count: null,
  owner: null,
  garage: null,
  drivers: [],
  photos: [],
} as never

describe('VehicleForm (edit)', () => {
  it('changing the chassis number of a draft needs a reason and sends only what changed', async () => {
    const onSubmit = setup({ mode: 'edit', initial: VEHICLE })
    const chassis = screen.getByLabelText('চেসিস নম্বর')
    expect(chassis).toBeEnabled()
    await userEvent.clear(chassis)
    await userEvent.type(chassis, 'NEW9')
    await userEvent.click(screen.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }))
    expect(onSubmit).not.toHaveBeenCalled()
    await userEvent.type(screen.getByLabelText('চেসিস বা মোটর নম্বর বদলের কারণ'), 'Typo')
    await userEvent.click(screen.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }))
    expect(onSubmit).toHaveBeenCalledWith({ chassis_no: 'NEW9' }, 'Typo')
  })

  it('locks chassis and motor once the vehicle is no longer a draft', () => {
    setup({ mode: 'edit', initial: { ...(VEHICLE as object), status: 'REGISTERED' } as never })
    expect(screen.getByLabelText('চেসিস নম্বর')).toBeDisabled()
    expect(screen.getByLabelText('মোটর নম্বর')).toBeDisabled()
    expect(screen.getByText('খসড়া অবস্থার পরে চেসিস ও মোটর নম্বর বদলানো যায় না।')).toBeInTheDocument()
  })
})
