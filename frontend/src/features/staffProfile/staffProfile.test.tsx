import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SignOff } from '@/features/fitness/components/SignOff'
import { renderWithProviders } from '@/test/utils'
import { StaffProfileForm } from './components/StaffProfileForm'
import type { StaffProfile } from './types'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const PROFILE: StaffProfile = {
  id: 'u1',
  email: 'clerk@dscc.local',
  phone: '01711111111',
  full_name_bn: 'কেরানি',
  full_name_en: 'Clerk',
  designation_bn: 'কেরানি',
  designation_en: 'Clerk',
  posting_office: null,
  employee_id: 'E-1',
  joining_date: '2020-01-05',
  blood_group: 'O+',
  emergency_contact_name: '',
  emergency_contact_phone: '',
  photo_file: null,
  signature_file: null,
  nid: '1987654324567',
  present_area: null,
  present_area_name_bn: '',
  present_area_name_en: '',
  present_area_other_text: '',
  present_ward: null,
  present_ward_overridden: false,
  present_address_line: '',
  present_address: '',
  postings: [],
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue([])
})

describe('StaffProfileForm', () => {
  it('self-service sends only changed basic fields and shows the official ones read-only', async () => {
    const onSubmit = vi.fn()
    renderWithProviders(
      <StaffProfileForm
        profile={PROFILE}
        admin={false}
        busy={false}
        error={null}
        onSubmit={onSubmit}
      />,
    )
    expect(screen.getByText('এগুলো শুধু অ্যাডমিন বদলাতে পারেন।')).toBeInTheDocument()
    expect(screen.queryByLabelText('কর্মচারী আইডি')).not.toBeInTheDocument()
    const phone = screen.getByLabelText('ফোন')
    await userEvent.clear(phone)
    await userEvent.type(phone, '01822222222')
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(onSubmit).toHaveBeenCalledWith({ phone: '01822222222' })
  })

  it('only the admin form reads the offices (B-019: staff editing their own profile got a 403)', async () => {
    const calls = () => mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    const { unmount } = renderWithProviders(
      <StaffProfileForm
        profile={PROFILE}
        admin={false}
        busy={false}
        error={null}
        onSubmit={vi.fn()}
      />,
    )
    await screen.findByLabelText('ফোন')
    expect(calls().filter((u) => u.includes('/iam/offices/'))).toEqual([])
    unmount()
    renderWithProviders(
      <StaffProfileForm profile={PROFILE} admin busy={false} error={null} onSubmit={vi.fn()} />,
    )
    await waitFor(() => expect(calls().some((u) => u.includes('/iam/offices/'))).toBe(true))
  })

  it('the admin form also edits the employee ID and designation', async () => {
    const onSubmit = vi.fn()
    renderWithProviders(
      <StaffProfileForm profile={PROFILE} admin busy={false} error={null} onSubmit={onSubmit} />,
    )
    const id = screen.getByLabelText('কর্মচারী আইডি')
    await userEvent.clear(id)
    await userEvent.type(id, 'E-9')
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith({ employee_id: 'E-9' }))
  })

  it('sends nothing when nothing changed', async () => {
    const onSubmit = vi.fn()
    renderWithProviders(
      <StaffProfileForm
        profile={PROFILE}
        admin={false}
        busy={false}
        error={null}
        onSubmit={onSubmit}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: 'সংরক্ষণ' }))
    expect(onSubmit).not.toHaveBeenCalled()
  })
})

describe('SignOff', () => {
  it('shows the inspector and the countersigner with designations and dates', () => {
    renderWithProviders(
      <SignOff
        inspector={{ bn: 'পরিদর্শক', en: 'Ismail' }}
        inspectorDesignation={{ bn: 'সিনিয়র পরিদর্শক', en: 'Senior Inspector' }}
        inspectedAt="2026-11-21T10:00:00+06:00"
        countersigner={{ bn: 'তারিক', en: 'Tariq' }}
        countersignerDesignation={{ bn: 'ট্রাফিক কর্মকর্তা', en: 'Traffic Officer' }}
        countersignedAt="2026-11-22T10:00:00+06:00"
      />,
    )
    expect(screen.getByText(/পরিদর্শক · সিনিয়র পরিদর্শক/)).toBeInTheDocument()
    expect(screen.getByText(/তারিক · ট্রাফিক কর্মকর্তা/)).toBeInTheDocument()
  })

  it('says it is waiting when nobody has countersigned', () => {
    renderWithProviders(
      <SignOff
        inspector={{ bn: 'পরিদর্শক', en: 'I' }}
        inspectorDesignation={{ bn: '', en: '' }}
        inspectedAt="2026-11-21T10:00:00+06:00"
        countersigner={null}
        countersignerDesignation={null}
        countersignedAt={null}
      />,
    )
    expect(screen.getByText('প্রতিস্বাক্ষরের অপেক্ষায়')).toBeInTheDocument()
  })
})
