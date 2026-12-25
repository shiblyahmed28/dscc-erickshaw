import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import VehiclesPage from '@/features/citizen/pages/VehiclesPage'
import { RegistrationCard } from './components/RegistrationCard'
import { RegistrationPanel } from './components/RegistrationPanel'
import { ServiceRequestDialog } from './components/ServiceRequestDialog'
import RegistrationsPage from './pages/RegistrationsPage'
import type { Registration } from './types'

vi.mock('@/shared/files/FileUpload', () => ({
  FileUpload: ({ onUploaded }: { onUploaded?: (f: { id: string }) => void }) => (
    <button type="button" onClick={() => onUploaded?.({ id: 'file-1' })}>
      upload-stub
    </button>
  ),
}))

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

const reg = (over: Partial<Registration> = {}): Registration => ({
  id: 'r1',
  registration_no: 'DSCC-ER-2026-000001',
  vehicle_id: 'v1',
  chassis_no: 'WCH000121',
  application_id: 'a1',
  plate_no_bn: 'ঢাকা দক্ষিণ-গ-০০০১',
  plate_no_en: 'Dhaka South-GA-0001',
  area_code_bn: 'গ',
  area_code_en: 'GA',
  plate_serial: 1,
  first_registered_on: '2026-11-21',
  valid_from: '2026-11-21',
  valid_until: '2038-11-20',
  economic_life_end: '2038-11-20',
  status: 'ACTIVE',
  status_reason: '',
  zone: { code: 'Z9', name_bn: 'গ', name_en: 'GA', colour_hex: '#2e7d32' },
  owner_name: { bn: 'রহিম', en: 'Rahim' },
  eligible: true,
  status_word: 'VALID',
  reasons: [],
  documents: { plate: true, card: false, blue_book: true },
  qr_svg: 'data:image/svg+xml;base64,AAAA',
  created_at: '2026-11-21T10:00:00+06:00',
  ...over,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.vehicles'])
})

describe('Registration card', () => {
  it('shows the plate in the zone colour with the QR, the dates and the status in words', () => {
    renderWithProviders(<RegistrationCard reg={reg()} />)
    const plate = screen.getByTestId('plate')
    expect(plate).toHaveTextContent('ঢাকা দক্ষিণ-গ-০০০১')
    expect(plate).toHaveStyle({ backgroundColor: 'rgb(46, 125, 50)' })
    expect(screen.getByTestId('plate-qr')).toHaveAttribute('src', 'data:image/svg+xml;base64,AAAA')
    expect(screen.getByText('বৈধ')).toBeInTheDocument()
    expect(screen.getAllByText('২০ নভেম্বর ২০৩৮')).toHaveLength(2) // valid until and life end
  })

  it('lists why a registration is not eligible', () => {
    renderWithProviders(
      <RegistrationCard
        reg={reg({ eligible: false, status_word: 'NOT_ELIGIBLE', reasons: ['NO_VALID_FITNESS'] })}
      />,
    )
    expect(screen.getByText('চলাচলের যোগ্য নয়')).toBeInTheDocument()
    expect(screen.getByText('বৈধ ফিটনেস সনদ নেই।')).toBeInTheDocument()
  })

  it('offers only the actions the user may take', async () => {
    mocks.apiFetch.mockResolvedValue({
      can_print: false,
      reasons: ['PLATE_FEE_REQUIRED'],
      cycle_no: 1,
      unpaid_invoices: [],
      fee_required: true,
      fee_paid: false,
      open_fee_invoice: null,
      can_create_fee_invoice: true,
      last_print: null,
    })
    const { unmount } = renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    unmount()
    as(['page.vehicles', 'registration.print_plate'])
    const printer = renderWithProviders(<RegistrationCard reg={reg()} />)
    // the print panel: the fee is unpaid, so printing is off and the invoice can be created
    expect(await screen.findByRole('button', { name: 'ছাপার ফির বিল তৈরি করুন' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'প্লেট ছাপুন' })).toBeDisabled()
    expect(
      screen.getByText('প্লেট আবার ছাপতে হলে আগে ছাপার ফি পরিশোধ করতে হবে।'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'নথি আবার তৈরি করুন' })).not.toBeInTheDocument()
    printer.unmount()
    as(['page.vehicles', 'registration.print_plate', 'registration.issue_documents'])
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(screen.getByRole('button', { name: 'ব্লু-বুকের পিডিএফ' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'কিউআর পুনরায় ইস্যু' })).toBeInTheDocument()
  })

  it('re-issuing the QR needs a reason and sends it', async () => {
    as(['page.vehicles', 'registration.issue_documents'])
    mocks.apiFetch.mockResolvedValue(reg())
    const user = userEvent.setup()
    renderWithProviders(<RegistrationCard reg={reg()} />)
    await user.click(screen.getByRole('button', { name: 'কিউআর পুনরায় ইস্যু' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'কিউআর পুনরায় ইস্যু' })
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'প্লেট হারিয়ে গেছে')
    await user.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/reissue-qr/', {
        method: 'POST',
        body: { reason: 'প্লেট হারিয়ে গেছে' },
      }),
    )
  })
})

describe('Registration card: the owner photo (X17)', () => {
  const status = (over: Record<string, unknown> = {}) => ({
    can_print: true,
    reasons: [],
    cycle_no: 1,
    unpaid_invoices: [],
    fee_required: false,
    fee_paid: false,
    open_fee_invoice: null,
    can_create_fee_invoice: false,
    has_photo: true,
    last_print: null,
    ...over,
  })

  it('tells the officer the photo is missing and offers to upload it', async () => {
    as(['page.vehicles', 'registration.print_card'])
    mocks.apiFetch.mockResolvedValue(status({ has_photo: false }))
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('মালিকের ছবি নেই')
    expect(screen.getByRole('button', { name: 'মালিকের ছবি আপলোড করুন' })).toBeEnabled()
    // X18-T9 (B-028): the panel also said all conditions were met and the card could be printed
    expect(screen.queryByText(/কার্ড ছাপা যাবে।/)).not.toBeInTheDocument()
  })

  it('shows no photo warning when the card has its photo', async () => {
    as(['page.vehicles', 'registration.print_card'])
    mocks.apiFetch.mockResolvedValue(status())
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(await screen.findByRole('button', { name: 'কার্ড ছাপুন' })).toBeEnabled()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'মালিকের ছবি আপলোড করুন' })).not.toBeInTheDocument()
  })

  it('a wrong photo on a printed card can be replaced by those who may re-print it', async () => {
    const last = { id: 'p1', cycle_no: 1, printed_at: '2026-12-01T10:00:00+06:00', invoice_no: '' }
    as(['page.vehicles', 'registration.print_card', 'card.reprint_defect'])
    mocks.apiFetch.mockResolvedValue(status({ last_print: last }))
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(await screen.findByRole('button', { name: 'মালিকের ছবি বদলান' })).toBeEnabled()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('re-printing a defective card is for the permitted, needs a reason and sends it', async () => {
    const last = { id: 'p1', cycle_no: 1, printed_at: '2026-12-01T10:00:00+06:00', invoice_no: '' }
    as(['page.vehicles', 'registration.print_card'])
    mocks.apiFetch.mockResolvedValue(status({ last_print: last }))
    const first = renderWithProviders(<RegistrationCard reg={reg()} />)
    await screen.findByRole('button', { name: 'কার্ডের পিডিএফ' })
    expect(screen.queryByRole('button', { name: /পুনর্মুদ্রণ/ })).not.toBeInTheDocument()
    first.unmount()

    as(['page.vehicles', 'registration.print_card', 'card.reprint_defect'])
    const user = userEvent.setup()
    renderWithProviders(<RegistrationCard reg={reg()} />)
    await user.click(await screen.findByRole('button', { name: 'পুনর্মুদ্রণ (ত্রুটিপূর্ণ কার্ড)' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'পুনর্মুদ্রণ (ত্রুটিপূর্ণ কার্ড)' })
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'ছবির ঘর ফাঁকা ছিল')
    await user.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/card-reprint-defect/', {
        method: 'POST',
        body: { reason: 'ছবির ঘর ফাঁকা ছিল' },
      }),
    )
  })
})

describe('Registration panel on the application', () => {
  it('an approved application whose issuance has not happened offers Retry', async () => {
    as(['page.applications', 'registration.issue_documents'])
    mocks.apiFetch.mockResolvedValue({})
    const user = userEvent.setup()
    renderWithProviders(
      <RegistrationPanel application={{ id: 'a1', state: 'REGISTERED', type: 'NEW' }} />,
    )
    expect(screen.getByText(/নিবন্ধন এখনও ইস্যু হয়নি/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'ইস্যু আবার চেষ্টা করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/applications/a1/retry-issuance/', {
        method: 'POST',
      }),
    )
  })

  it('an issued application shows its registration; other states show nothing', async () => {
    mocks.apiFetch.mockResolvedValue({ count: 1, results: [reg()] })
    const issued = renderWithProviders(
      <RegistrationPanel application={{ id: 'a1', state: 'READY_FOR_COLLECTION', type: 'NEW' }} />,
    )
    expect(await screen.findByTestId('plate')).toBeInTheDocument()
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toContain('application=a1')
    issued.unmount()
    const other = renderWithProviders(
      <RegistrationPanel
        application={{ id: 'a2', state: 'UNDER_DSCC_VERIFICATION', type: 'NEW' }}
      />,
    )
    expect(other.container).toBeEmptyDOMElement()
  })
})

describe('Registration panel of a request', () => {
  it('a finished transfer shows the registration it changed, not "no permission"', async () => {
    mocks.apiFetch.mockResolvedValue(reg())
    renderWithProviders(
      <RegistrationPanel
        application={{ id: 't1', state: 'COLLECTED', type: 'TRANSFER', registration_id: 'r9' }}
      />,
    )
    expect(await screen.findByTestId('plate')).toBeInTheDocument()
    const paths = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    expect(paths.some((p) => p.endsWith('/r9/'))).toBe(true)
    expect(paths.some((p) => p.includes('application='))).toBe(false)
  })
})

describe('Registrations page', () => {
  it('lists plates with status and sends the search with the filters', async () => {
    mocks.apiFetch.mockResolvedValue({ count: 1, results: [reg()] })
    const user = userEvent.setup()
    renderWithProviders(<RegistrationsPage />)
    const list = await screen.findByRole('list', { name: 'নিবন্ধনসমূহ' })
    expect(within(list).getByText('ঢাকা দক্ষিণ-গ-০০০১')).toBeInTheDocument()
    expect(within(list).getByText('DSCC-ER-2026-000001')).toBeInTheDocument()
    await user.type(screen.getByLabelText('প্লেট, নম্বর বা চেসিস'), 'GA-0001')
    await user.selectOptions(screen.getByLabelText('চলাচলের যোগ্য'), 'true')
    await user.click(screen.getByRole('button', { name: 'প্রয়োগ' }))
    await waitFor(() => {
      const last = String(mocks.apiFetch.mock.calls.at(-1)?.[0])
      expect(last).toContain('search=GA-0001')
      expect(last).toContain('eligible=true')
    })
  })
})

describe('Citizen: my e-rickshaws', () => {
  it('shows the plate, status and QR, and downloads only what exists', async () => {
    mocks.apiFetch.mockResolvedValue([
      {
        id: 'v1',
        chassis_no: 'WCH000121',
        motor_no: 'M1',
        model_name: 'Model X',
        passenger_capacity: 4,
        status: 'REGISTERED',
        op_zone_code: 'Z9',
        colour_hex: '#2e7d32',
        registration: {
          registration_no: 'DSCC-ER-2026-000001',
          plate_no_bn: 'ঢাকা দক্ষিণ-গ-০০০১',
          plate_no_en: 'Dhaka South-GA-0001',
          area_code_bn: 'গ',
          area_code_en: 'GA',
          plate_serial: 1,
          status: 'ACTIVE',
          status_word: 'VALID',
          valid_until: '2038-11-20',
          qr_svg: 'data:image/svg+xml;base64,AAAA',
          has_blue_book: true,
          has_plate: false,
        },
      },
      {
        id: 'v2',
        chassis_no: 'WCH000122',
        motor_no: 'M2',
        model_name: 'Model Y',
        passenger_capacity: 2,
        status: 'DRAFT',
        op_zone_code: null,
        colour_hex: null,
        registration: null,
      },
    ])
    renderWithProviders(<VehiclesPage />)
    expect(await screen.findByTestId('plate')).toHaveTextContent('ঢাকা দক্ষিণ-গ-০০০১')
    expect(screen.getByText('বৈধ')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'ব্লু-বুক ডাউনলোড' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'প্লেট ডাউনলোড' })).not.toBeInTheDocument()
    expect(screen.getAllByTestId('plate')).toHaveLength(1) // the unregistered one has no plate
  })
})

describe('Suspend and reinstate', () => {
  it('suspends an active registration with the reason typed', async () => {
    as(['page.vehicles', 'registration.suspend'])
    mocks.apiFetch.mockResolvedValue(reg({ status: 'SUSPENDED' }))
    const user = userEvent.setup()
    renderWithProviders(<RegistrationCard reg={reg()} />)
    await user.click(screen.getByRole('button', { name: 'নিবন্ধন স্থগিত করুন' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByRole('textbox'), 'unpaid fines')
    await user.click(within(dialog).getByRole('button', { name: 'নিবন্ধন স্থগিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/suspend/', {
        method: 'POST',
        body: { reason: 'unpaid fines' },
      }),
    )
  })

  it('offers reinstatement for a suspended one and shows why it was suspended', () => {
    as(['page.vehicles', 'registration.suspend'])
    renderWithProviders(
      <RegistrationCard reg={reg({ status: 'SUSPENDED', status_reason: 'unpaid fines' })} />,
    )
    expect(screen.getByRole('button', { name: 'নিবন্ধন পুনরায় সচল করুন' })).toBeInTheDocument()
    expect(screen.getByText(/unpaid fines/)).toBeInTheDocument()
  })

  it('shows neither without the permission', () => {
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(screen.queryByRole('button', { name: 'নিবন্ধন স্থগিত করুন' })).not.toBeInTheDocument()
  })
})

describe('Service requests', () => {
  it('sends only the battery values that were filled in', async () => {
    as(['page.vehicles', 'application.create_counter'])
    mocks.apiFetch.mockResolvedValue({ application_no: 'VEH-2026-000001' })
    const user = userEvent.setup()
    renderWithProviders(<RegistrationCard reg={reg()} />)
    await user.click(screen.getByRole('button', { name: 'ব্যাটারি পরিবর্তন' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('ধারণক্ষমতা (Ah)'), '100')
    await user.click(within(dialog).getByRole('button', { name: /পাঠান|জমা/ }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/service-requests/', {
        method: 'POST',
        body: { type: 'VEHICLE_CHANGE', payload: { capacity_ah: '100' }, files: {} },
      }),
    )
  })

  it('asks for the proof before a change of name can be sent', async () => {
    as(['page.vehicles', 'application.create_counter'])
    // the address fields load their lists; only the request answers with a number
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.endsWith('/service-requests/') ? { application_no: 'OWC-2026-000001' } : [],
      ),
    )
    const user = userEvent.setup()
    renderWithProviders(
      <ServiceRequestDialog
        kind="OWNER_CHANGE"
        registrationId="r1"
        vehicleId="v1"
        onClose={() => {}}
      />,
    )
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('নাম (ইংরেজি)'), 'NEW NAME')
    const send = within(dialog).getByRole('button', { name: 'অনুরোধ জমা দিন' })
    expect(send).toBeDisabled()
    await user.click(within(dialog).getByRole('button', { name: 'upload-stub' }))
    await user.click(send)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/registrations/r1/service-requests/', {
        method: 'POST',
        body: {
          type: 'OWNER_CHANGE',
          payload: { name_en: 'NEW NAME' },
          files: { name_proof: 'file-1' },
        },
      }),
    )
  })

  it('is not offered without the counter permission', () => {
    renderWithProviders(<RegistrationCard reg={reg()} />)
    expect(screen.queryByRole('button', { name: 'ব্যাটারি পরিবর্তন' })).not.toBeInTheDocument()
  })
})

describe('Service requests in the citizen portal', () => {
  it('names a new driver by NID and sends it to the portal route', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(path.endsWith('/drivers/') ? [] : { application_no: 'DRC-2026-000001' }),
    )
    const user = userEvent.setup()
    renderWithProviders(
      <ServiceRequestDialog citizen kind="DRIVER_CHANGE" vehicleId="v1" onClose={() => {}} />,
    )
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('নতুন চালকের এনআইডি নম্বর'), '9990000123')
    await user.click(within(dialog).getByRole('button', { name: 'অনুরোধ জমা দিন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/vehicles/v1/service-requests/', {
        method: 'POST',
        body: {
          type: 'DRIVER_CHANGE',
          payload: { action: 'ADD', driver_nid: '9990000123', shift: 'DAY' },
          files: {},
        },
      }),
    )
  })
})
