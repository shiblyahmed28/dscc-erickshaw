import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import applications from '@/locales/bn/applications.json'
import common from '@/locales/bn/common.json'
import { renderWithProviders } from '@/test/utils'
import ApplicationDetailPage from './pages/ApplicationDetailPage'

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
vi.mock('@/features/registration/components/RegistrationPanel', () => ({
  RegistrationPanel: () => null,
}))
vi.mock('@/features/appeals/components/RejectionActions', () => ({ RejectionActions: () => null }))
vi.mock('./components/RegistrationAreaPanel', () => ({ RegistrationAreaPanel: () => null }))

const REQUEST = {
  id: 'a1',
  application_no: 'VEH-2026-000001',
  type: 'VEHICLE_CHANGE',
  state: 'DRAFT',
  submitted_at: '2026-11-30T10:00:00+06:00',
  sla_due_on: '2026-12-10',
  flags: [],
  documents: [],
  form_data: {},
  vehicle_id: 'v1',
  chassis_no: 'CH-1',
  owner_name_bn: 'করিম মিয়া',
  owner_name_en: 'Karim Mia',
  op_zone_code: 'Z1',
  colour_hex: null,
  applicant_person_id: null,
  assisted_by_name: '',
  can_edit: false,
  service_request: {
    rows: [{ key: 'battery_type', before: 'LEAD_ACID', after: 'LIFEPO4' }],
  },
}

beforeEach(() => {
  mocks.me = {
    data: {
      permissions: ['application.create_counter', 'page.vehicles'],
      scopes: {},
      all_scope_codes: ['application.create_counter'],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) =>
    Promise.resolve(path.endsWith('/timeline/') ? [] : REQUEST),
  )
})

function page() {
  return renderWithProviders(
    <Routes>
      <Route path="/applications/:id" element={<ApplicationDetailPage />} />
    </Routes>,
    { route: '/applications/a1' },
  )
}

describe('A service request', () => {
  it('says whose request it is and links to the vehicle', async () => {
    page()
    expect(await screen.findByText('করিম মিয়া')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'CH-1' })).toHaveAttribute('href', '/vehicles/v1')
  })

  it('shows the current value beside the requested one, in words, and its fee as due', async () => {
    page()
    const panel = await screen.findByRole('region', { name: applications.requested.title })
    const row = within(panel).getByRole('row', { name: /ব্যাটারির ধরন/ })
    expect(
      within(row)
        .getAllByRole('cell')
        .map((c) => c.textContent),
    ).toHaveLength(2)
    expect(row).not.toHaveTextContent('LEAD_ACID')
    expect(row).toHaveTextContent('LiFePO4')
    expect(screen.getByText(applications.requested.feeDue)).toBeInTheDocument()
    expect(screen.getByText(applications.type.VEHICLE_CHANGE)).toBeInTheDocument()
    // no empty Form-1 sections
    expect(
      screen.queryByRole('region', { name: applications.detail.garage }),
    ).not.toBeInTheDocument()
  })

  it('a fitness renewal, which asks for no change, also names its owner and vehicle', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve(
        path.endsWith('/timeline/')
          ? []
          : { ...REQUEST, type: 'FITNESS_RENEWAL', service_request: null },
      ),
    )
    page()
    expect(await screen.findByText('করিম মিয়া')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'CH-1' })).toHaveAttribute('href', '/vehicles/v1')
    // the driver of the registration is not on this request: no "no driver"
    expect(screen.queryByText(applications.detail.noDriver)).not.toBeInTheDocument()
  })

  it('can be withdrawn while the fee is unpaid', async () => {
    const user = userEvent.setup()
    page()
    await user.click(await screen.findByRole('button', { name: applications.requested.withdraw }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByRole('textbox'), 'asked by mistake')
    await user.click(within(dialog).getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/drafts/a1/withdraw/', {
        method: 'POST',
        body: { reason: 'asked by mistake' },
      }),
    )
  })
})

it('lets the operator go on with a form that is not handed in (B-102)', async () => {
  const form = {
    ...REQUEST,
    type: 'NEW',
    state: 'FORM_BOUGHT',
    submitted_at: null,
    vehicle_id: null,
    chassis_no: '',
    can_edit: true,
    service_request: null,
  }
  mocks.apiFetch.mockImplementation((path?: string) =>
    Promise.resolve(path?.endsWith('/timeline/') ? [] : form),
  )
  page()
  expect(await screen.findByRole('link', { name: applications.detail.continue })).toHaveAttribute(
    'href',
    '/applications/drafts/a1',
  )
  // before hand-in: no word of a duplicate number
  expect(screen.getByText(new RegExp(applications.detail.vehicleOpen))).toBeInTheDocument()
})
