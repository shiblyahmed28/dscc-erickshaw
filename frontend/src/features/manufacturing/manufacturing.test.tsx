import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import common from '@/locales/bn/common.json'
import man from '@/locales/bn/manufacturer.json'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { IssuePanel } from './components/IssuePanel'
import { ManufacturerForm } from './components/ManufacturerForm'
import { ManufacturerSections } from './components/ManufacturerSections'
import SpeedometersPage from './pages/SpeedometersPage'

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
// the map needs a real layout engine; the number fields are the keyboard path to the same value
vi.mock('@/shared/map/LocationPicker', () => ({ LocationPicker: () => null }))

const OPTIONS = {
  speedometers: [{ id: 'sp1', maker: 'মেঘনা', model_name: 'MSI-25', buet_approval_no: 'BUET/1' }],
  max_speed_limiter_kmh: '25',
  max_horn_db: '40',
  seats: [2, 4],
  battery_types: ['LEAD_ACID', 'LITHIUM_ION'],
  max_owners: 20,
}
const f = man.application.field
const onDirty = vi.fn()

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  onDirty.mockClear()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/citizen/manufacturer-options/')) return Promise.resolve(OPTIONS)
    if (path.startsWith('/manufacturing/speedometers/'))
      return Promise.resolve({ count: 0, results: [] })
    return Promise.resolve({})
  })
})

const card = (name: string) => within(screen.getByRole('form', { name }))
const save = (name: string) => card(name).getByRole('button', { name: man.application.save })

describe('manufacturer application form (X5.1)', () => {
  it('saves a half-filled part without its empty fields', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ManufacturerForm applicationId="a1" sections={{}} onDirty={onDirty} />)
    await user.type(
      card(man.application.section.company).getByLabelText(f.name_en),
      'Padma E-Vehicle',
    )
    await user.click(save(man.application.section.company))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/a1/form/', {
        method: 'PUT',
        body: { sections: { company: { name_en: 'Padma E-Vehicle' } } },
      }),
    )
  })

  it('offers only the listed speedometers and sends the directors', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ManufacturerForm applicationId="a1" sections={{}} onDirty={onDirty} />)
    await screen.findByRole('option', { name: 'মেঘনা · MSI-25 · BUET/1' })
    const owners = card(man.application.section.owners)
    await user.type(owners.getByLabelText(f.person_name), 'সাবরিনা হক')
    await user.type(owners.getByLabelText(f.nid), '6012458793')
    await user.type(owners.getByLabelText(f.mobile), '01819001245')
    await user.click(save(man.application.section.owners))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/licence-applications/a1/form/', {
        method: 'PUT',
        body: {
          sections: {
            owners: {
              people: [{ name: 'সাবরিনা হক', nid: '6012458793', mobile: '01819001245' }],
            },
          },
        },
      }),
    )
  })

  it('tells the page about a part that was changed and not saved', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ManufacturerForm applicationId="a1" sections={{}} onDirty={onDirty} />)
    const company = card(man.application.section.company)
    await user.type(company.getByLabelText(f.name_en), 'Padma')
    expect(onDirty).toHaveBeenLastCalledWith('company', true)
    await user.click(save(man.application.section.company))
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith('company', false))
  })

  it('names the fields the server refused', async () => {
    mocks.apiFetch.mockImplementation((path: string) =>
      path.startsWith('/citizen/manufacturer-options/')
        ? Promise.resolve(OPTIONS)
        : Promise.reject(
            new ApiError({
              status: 422,
              type: 'business_rule',
              code: 'MFR_FORM_INVALID',
              messageBn: 'ফরমের কিছু তথ্য সঠিক নয়।',
              messageEn: 'Some details are not valid.',
              data: { fields: ['company.tin_no'] },
            }),
          ),
    )
    const user = userEvent.setup()
    renderWithProviders(<ManufacturerForm applicationId="a1" sections={{}} onDirty={onDirty} />)
    await user.click(save(man.application.section.company))
    expect(await screen.findByRole('alert')).toHaveTextContent(f.tin_no)
  })

  it('shows a reviewer the directors and the speedometer', () => {
    renderWithProviders(
      <ManufacturerSections
        sections={{
          company: { name_en: 'Padma', factory_lat: 23.7, factory_lon: 90.4 },
          owners: { people: [{ name: 'সাবরিনা হক', nid: '6012458793', mobile: '01819001245' }] },
          model: { speedometer: { maker: 'মেঘনা', model: 'MSI-25', buet_approval_no: 'BUET/1' } },
        }}
      />,
    )
    expect(screen.getByText('6012458793')).toBeInTheDocument()
    expect(screen.getByText('মেঘনা · MSI-25 · BUET/1')).toBeInTheDocument()
    expect(screen.getByText('23.7, 90.4')).toBeInTheDocument()
  })

  it('lets only a speedometer manager add one', async () => {
    as(['page.speedometers'])
    const { unmount } = renderWithProviders(<SpeedometersPage />)
    expect(await screen.findByText(man.speedometers.none)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: man.speedometers.add })).toBeNull()
    unmount()
    as(['page.speedometers', 'speedometer.manage'])
    renderWithProviders(<SpeedometersPage />)
    expect(await screen.findByRole('button', { name: man.speedometers.add })).toBeInTheDocument()
  })
})

describe('issuing the licence (X5.2)', () => {
  const PREVIEW = {
    waiting: true,
    issued: false,
    company_bn: 'পদ্মা ই-ভেহিকল লিমিটেড',
    company_en: 'Padma E-Vehicle Limited',
    model_name: 'Padma Rider',
    seats: 2,
    quota: 40,
    login_email: 'info@padma-ev.example',
    email_usable: true,
  }

  it('issues with the committee quota and the login email the officer corrected', async () => {
    mocks.apiFetch.mockResolvedValue({ ...PREVIEW, email_usable: false })
    const user = userEvent.setup()
    renderWithProviders(<IssuePanel applicationId="a1" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(man.issue.emailTaken)
    const email = screen.getByLabelText(man.issue.email)
    await user.clear(email)
    await user.type(email, 'office@padma-ev.example')
    await user.click(screen.getByRole('button', { name: man.issue.do }))
    await user.click(await screen.findByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/manufacturing/applications/a1/issue/', {
        method: 'POST',
        body: { login_email: 'office@padma-ev.example', quota: 40 },
      }),
    )
  })

  it('offers no other address when the company one can be used', async () => {
    mocks.apiFetch.mockResolvedValue(PREVIEW)
    renderWithProviders(<IssuePanel applicationId="a1" />)
    expect(await screen.findByRole('button', { name: man.issue.do })).toBeEnabled()
    expect(screen.queryByLabelText(man.issue.email)).not.toBeInTheDocument()
    expect(screen.getByText(/info@padma-ev\.example/)).toBeInTheDocument()
  })

  it('asks for the quota when no committee set one', async () => {
    mocks.apiFetch.mockResolvedValue({ ...PREVIEW, quota: null })
    const user = userEvent.setup()
    renderWithProviders(<IssuePanel applicationId="a1" />)
    const button = await screen.findByRole('button', { name: man.issue.do })
    expect(button).toBeDisabled()
    await user.type(screen.getByLabelText(man.issue.quota), '12')
    expect(button).toBeEnabled()
  })
})
