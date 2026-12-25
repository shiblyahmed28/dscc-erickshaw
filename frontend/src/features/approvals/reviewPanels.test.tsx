import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ap from '@/locales/bn/approvals.json'
import { renderWithProviders } from '@/test/utils'
import {
  ApplicantChecks,
  ChecksPanel,
  ClockPanel,
  Documents,
  GarageChange,
  HistoryPanel,
  WaitingPanel,
} from './components/ReviewPanels'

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

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as([])
})

describe('Decision clock', () => {
  it('says the clock has not started before the fee is paid', () => {
    renderWithProviders(
      <ClockPanel
        clock={{ formally_received_on: null, legal_due_on: null, days_left: null, sla_days: 30 }}
      />,
    )
    expect(screen.getByText('নিবন্ধন ফি পরিশোধের দিন থেকে ঘড়ি চলে।')).toBeInTheDocument()
  })

  it('shows the due day and the working days left, and turns red when overdue', () => {
    const { unmount } = renderWithProviders(
      <ClockPanel
        clock={{
          formally_received_on: '2026-12-01',
          legal_due_on: '2027-01-14',
          days_left: 12,
          sla_days: 30,
        }}
      />,
    )
    const panel = screen.getByTestId('clock-panel')
    expect(panel).toHaveTextContent('আর ১২ কার্যদিবস')
    expect(panel).toHaveTextContent('মোট ৩০ কার্যদিবস')
    unmount()
    renderWithProviders(
      <ClockPanel
        clock={{
          formally_received_on: '2026-12-01',
          legal_due_on: '2027-01-14',
          days_left: -2,
          sla_days: 30,
        }}
      />,
    )
    expect(screen.getByTestId('clock-panel')).toHaveTextContent('২ কার্যদিবস পেরিয়ে গেছে')
  })
})

describe('Applicant checks', () => {
  const draw = (nid: boolean, link: boolean) =>
    renderWithProviders(
      <ApplicantChecks
        app={
          {
            id: 'a1',
            channel: 'ONLINE',
            applicant_person_id: null,
            applicant_verified: { nid, link },
          } as never
        }
        task={{ can_verify: true } as never}
      />,
    )

  it('offers the two buttons until each check is recorded, then says it is done', () => {
    as(['person.verify_nid'])
    const { unmount } = draw(false, false)
    expect(screen.getAllByRole('button')).toHaveLength(2)
    unmount()
    draw(true, true)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.getByText('এনআইডি যাচাই করা হয়েছে')).toBeInTheDocument()
    expect(screen.getByText('নাগরিকের সংযোগ নিশ্চিত করা হয়েছে')).toBeInTheDocument()
  })
})

describe('Automatic checks', () => {
  const checks = [
    { code: 'AGE', status: 'PASS' as const, run_at: '2026-12-01T10:00:00Z' },
    { code: 'NID_MOCK', status: 'WARN' as const, run_at: '2026-12-01T10:00:00Z' },
  ]

  it('lists each check with its result and offers to run them again to the officer who acts', async () => {
    mocks.apiFetch.mockResolvedValue({ checks: [] })
    renderWithProviders(<ChecksPanel applicationId="a1" checks={checks} canRerun />)
    const panel = screen.getByTestId('checks-panel')
    expect(within(panel).getByText('মালিকের বয়স')).toBeInTheDocument()
    expect(within(panel).getByText('দেখা প্রয়োজন')).toBeInTheDocument()
    await userEvent.click(within(panel).getByRole('button', { name: 'যাচাই আবার চালান' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/applications/a1/recheck/', {
        method: 'POST',
      }),
    )
  })

  it('has no re-run button for someone who cannot act, and says when nothing ran', () => {
    const { unmount } = renderWithProviders(
      <ChecksPanel applicationId="a1" checks={checks} canRerun={false} />,
    )
    expect(screen.queryByRole('button', { name: 'যাচাই আবার চালান' })).toBeNull()
    unmount()
    renderWithProviders(<ChecksPanel applicationId="a1" checks={[]} canRerun={false} />)
    expect(screen.getByText('এখনও কোনো যাচাই চলেনি।')).toBeInTheDocument()
  })
})

describe('Status history', () => {
  it('shows each status with who moved it and why', () => {
    renderWithProviders(
      <HistoryPanel
        history={[
          {
            state: 'UNDER_DSCC_VERIFICATION',
            label: { bn: 'যাচাই চলছে', en: 'Under verification' },
            at: '2026-12-01T10:00:00Z',
          },
          {
            state: 'RETURNED',
            label: { bn: 'ফেরত', en: 'Returned' },
            at: '2026-12-02T10:00:00Z',
            actor: 'Karim',
            actor_bn: 'করিম',
            note: 'NID copy unclear',
          },
        ]}
      />,
    )
    const panel = screen.getByTestId('history-panel')
    expect(panel).toHaveTextContent('সিস্টেম')
    expect(panel).toHaveTextContent('করিম') // the page is in Bangla
    expect(panel).toHaveTextContent('NID copy unclear')
  })
})

describe('Garage change', () => {
  const options = [
    {
      id: 'g2',
      garage_no: 'GAR-0002',
      name_bn: 'ধানমন্ডি গ্যারেজ',
      name_en: 'Dhanmondi garage',
      ward_number: 15,
      zone_code: 'Z2',
      zone_colour: '#2e7d32',
    },
  ]

  it('is hidden without the permission', () => {
    renderWithProviders(<GarageChange applicationId="a1" />)
    expect(screen.queryByRole('button', { name: 'গ্যারেজ বদলান' })).toBeNull()
  })

  it('picks an approved garage, asks for a reason and posts both', async () => {
    as(['application.change_garage'])
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url.endsWith('/garage-options/') ? options : {}),
    )
    renderWithProviders(<GarageChange applicationId="a1" />)
    await userEvent.click(screen.getByRole('button', { name: 'গ্যারেজ বদলান' }))
    const dialog = await screen.findByRole('dialog')
    const save = within(dialog).getByRole('button', { name: 'গ্যারেজ বদলান' })
    expect(save).toBeDisabled()
    await userEvent.selectOptions(await within(dialog).findByLabelText('অনুমোদিত গ্যারেজ'), 'g2')
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'কাছের গ্যারেজ')
    await userEvent.click(save)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/applications/a1/garage/', {
        method: 'POST',
        body: { garage: 'g2', reason: 'কাছের গ্যারেজ' },
      }),
    )
  })
})

describe('Waiting for (X9.4)', () => {
  it('names who is waited for, since when, and what the citizen sees', () => {
    renderWithProviders(
      <WaitingPanel
        tracker={{
          state: 'UNDER_DSCC_VERIFICATION',
          next_step: {
            code: 'WAIT_DSCC',
            title_bn: 'ডিএসসিসির অপেক্ষা',
            title_en: 'Waiting for DSCC',
            blocking_party: 'DSCC',
          },
          waiting_for: { party: 'DSCC', since: '2026-12-01T10:00:00+06:00' },
          clock: { formally_received_on: null, legal_due_on: null, days_left: null, sla_days: 30 },
          history: [],
        }}
      />,
    )
    const box = screen.getByTestId('waiting-panel')
    expect(box).toHaveTextContent('ডিএসসিসি-এর')
    expect(box).toHaveTextContent('ডিএসসিসির অপেক্ষা') // what the citizen sees
  })
})

describe('Documents', () => {
  it('does not offer to verify a paper that is verified already', () => {
    const doc = (id: string, status: string) => ({
      id,
      type: 'NID_COPY',
      status,
      file: { id: `f${id}`, original_name: `${id}.png`, mime: 'image/png' },
    })
    renderWithProviders(
      <Documents
        canVerify
        app={{ id: 'a1', documents: [doc('1', 'VERIFIED'), doc('2', 'PENDING')] } as never}
      />,
    )
    const verify = screen.getAllByRole('button', { name: /^(Verify|যাচাই করুন)$/ })
    expect(verify[0]).toBeDisabled()
    expect(verify[1]).toBeEnabled()
  })

  it('asks why a paper is rejected, sends the reason and shows it', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue({})
    const doc = (id: string, status: string, remarks = '') => ({
      id,
      type: 'NID_COPY',
      status,
      remarks,
      file: { id: `f${id}`, original_name: `${id}.png`, mime: 'image/png' },
    })
    renderWithProviders(
      <Documents
        canVerify
        app={
          { id: 'a1', documents: [doc('1', 'PENDING'), doc('2', 'REJECTED', 'ছবি ঝাপসা')] } as never
        }
      />,
    )
    expect(screen.getByText('ছবি ঝাপসা')).toBeInTheDocument()
    await user.click(screen.getAllByRole('button', { name: ap.docs.reject })[0] as HTMLElement)
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: ap.docs.reject })
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'স্বাক্ষর নেই')
    await user.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/applications/a1/documents/1/verify/', {
        method: 'POST',
        body: { status: 'REJECTED', remarks: 'স্বাক্ষর নেই' },
      }),
    )
  })
})
