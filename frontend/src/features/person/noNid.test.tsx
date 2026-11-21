import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { PersonEntry } from '@/features/applications/components/PersonEntry'
import VehicleCreatePage from '@/features/vehicles/pages/VehicleCreatePage'
import { renderWithProviders } from '@/test/utils'
import { MaskedNid } from './components/MaskedNid'
import { SimilarPeople } from './components/SimilarPeople'
import PersonCreatePage from './pages/PersonCreatePage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const SIMILAR = {
  id: 'p-twin',
  name_bn: 'করিম মিয়া',
  name_en: 'KARIM MIA',
  nid_masked: '',
  has_nid: false,
  mobile: '017••••4521',
  owner_no: null,
  driver_no: 'DRV-1',
  is_owner: false,
  is_driver: true,
  present_ward: null,
  present_ward_number: null,
  nid_verify_status: 'UNVERIFIED',
}

function routeApi(map: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in map) return Promise.resolve(map[key])
    if (url.startsWith('/geo/wards')) return Promise.resolve([])
    return Promise.reject(new Error(`unexpected ${key}`))
  })
}

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['person.create', 'page.owners', 'vehicle.manage'])
})

async function fillMinimalPerson(name = 'সুমন') {
  await userEvent.type(await screen.findByLabelText('নাম (বাংলা)'), name)
  await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1990-01-01')
  await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'MALE')
}

describe('MaskedNid', () => {
  it('says "NID not recorded" and offers no reveal button for a person without a NID', () => {
    renderWithProviders(<MaskedNid personId="p1" masked="" />)
    expect(screen.getByText('এনআইডি নথিভুক্ত নেই')).toBeInTheDocument()
    expect(screen.queryByRole('button')).toBeNull()
  })
})

describe('Add person without a NID', () => {
  it('can be started without a NID and is saved without a nid field', async () => {
    routeApi({
      'POST /person/persons/': { id: 'new1', has_nid: false },
      'POST /person/persons/similar/': [],
    })
    renderWithProviders(
      <Routes>
        <Route path="/" element={<PersonCreatePage />} />
        <Route path="/persons/:id" element={<p>person page</p>} />
      </Routes>,
    )
    await userEvent.click(await screen.findByRole('button', { name: 'এনআইডি ছাড়া এগিয়ে যান' }))
    expect(screen.getByText(/এনআইডি নেই: ব্যক্তিকে যোগ করা হবে/)).toBeInTheDocument()
    await fillMinimalPerson()
    await userEvent.click(screen.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }))
    await waitFor(() => {
      const call = mocks.apiFetch.mock.calls.find(
        (c) => c[0] === '/person/persons/' && c[1]?.method === 'POST',
      )
      expect(call).toBeTruthy()
      expect(call?.[1].body).not.toHaveProperty('nid')
      expect(call?.[1].body).toMatchObject({ name_bn: 'সুমন', gender: 'MALE' })
    })
    expect(await screen.findByText('person page')).toBeInTheDocument()
  })

  it('warns about similar existing people while typing, without blocking', async () => {
    routeApi({
      'POST /person/persons/similar/': [SIMILAR],
      'POST /person/persons/': { id: 'new1' },
    })
    renderWithProviders(<PersonCreatePage />)
    await userEvent.click(await screen.findByRole('button', { name: 'এনআইডি ছাড়া এগিয়ে যান' }))
    await fillMinimalPerson('করিম মিয়া')
    const hint = await screen.findByRole('status')
    expect(hint).toHaveTextContent('এঁরা একই ব্যক্তি হতে পারেন')
    expect(within(hint).getByRole('link', { name: 'করিম মিয়া' })).toHaveAttribute(
      'href',
      '/persons/p-twin',
    )
    expect(hint).toHaveTextContent('এনআইডি নথিভুক্ত নেই')
    expect(screen.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' })).toBeEnabled()
  })

  it('still sends the NID when one is checked first', async () => {
    routeApi({ 'POST /person/persons/lookup/': null, 'POST /person/persons/': { id: 'n2' } })
    renderWithProviders(<PersonCreatePage />)
    await userEvent.type(await screen.findByLabelText('এনআইডি নম্বর'), '9991234567')
    await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
    await fillMinimalPerson()
    await userEvent.click(await screen.findByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }))
    await waitFor(() => {
      const call = mocks.apiFetch.mock.calls.find(
        (c) => c[0] === '/person/persons/' && c[1]?.method === 'POST',
      )
      expect(call?.[1].body).toMatchObject({ nid: '9991234567' })
    })
  })
})

describe('SimilarPeople', () => {
  it('shows nothing until there is a name and birth date, or a mobile', () => {
    routeApi({})
    const { container } = renderWithProviders(
      <SimilarPeople query={{ name_bn: 'ক', date_of_birth: null, mobile: '' }} />,
    )
    expect(container).toBeEmptyDOMElement()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})

describe('Wizard owner entry without a NID', () => {
  it('has a "No NID" button that opens the form and stores the person without a NID', async () => {
    routeApi({ 'POST /person/persons/similar/': [] })
    const onChange = vi.fn()
    renderWithProviders(<PersonEntry value={undefined} onChange={onChange} />)
    await userEvent.click(await screen.findByRole('button', { name: 'এনআইডি নেই' }))
    expect(screen.getByText(/এনআইডি নেই: ব্যক্তিকে এনআইডি ছাড়া যোগ করা হবে/)).toBeInTheDocument()
    await fillMinimalPerson()
    await userEvent.click(screen.getByRole('button', { name: 'এই তথ্য ব্যবহার করুন' }))
    expect(onChange).toHaveBeenCalledTimes(1)
    const block = onChange.mock.calls[0]?.[0] as { mode: string; person: Record<string, unknown> }
    expect(block.mode).toBe('new')
    expect(block.person).not.toHaveProperty('nid')
    expect(block.person).toMatchObject({ name_bn: 'সুমন' })
  })

  it('shows a saved person without a NID as "NID not recorded"', () => {
    renderWithProviders(
      <PersonEntry
        value={{ mode: 'new', summary: { name_bn: 'সুমন', name_en: '', nid_masked: '', age: 30 } }}
        onChange={vi.fn()}
      />,
    )
    expect(screen.getByText('এনআইডি নথিভুক্ত নেই')).toBeInTheDocument()
  })
})

describe('Add e-rickshaw: a new owner without a NID', () => {
  it('opens a quick form, creates the owner (no nid) and picks them', async () => {
    routeApi({
      'GET /person/owners/': { count: 0, next: null, previous: null, results: [] },
      'GET /person/persons/': { count: 0, next: null, previous: null, results: [] },
      'POST /person/persons/': { ...SIMILAR, id: 'owner-new', name_bn: 'সুমন', name_en: '' },
      'POST /person/persons/similar/': [],
    })
    renderWithProviders(<VehicleCreatePage />)
    await userEvent.click(await screen.findByRole('button', { name: 'নতুন মালিক যোগ করুন' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/এনআইডি ঐচ্ছিক/)).toBeInTheDocument()
    await userEvent.type(within(dialog).getByLabelText('নাম (বাংলা)'), 'সুমন')
    await userEvent.type(within(dialog).getByLabelText('জন্ম তারিখ'), '1990-01-01')
    await userEvent.selectOptions(within(dialog).getByLabelText('লিঙ্গ'), 'MALE')
    await userEvent.click(within(dialog).getByRole('button', { name: 'এই মালিককে যোগ করুন' }))
    await waitFor(() => {
      const call = mocks.apiFetch.mock.calls.find(
        (c) => c[0] === '/person/persons/' && c[1]?.method === 'POST',
      )
      expect(call?.[1].body).toMatchObject({ as_owner: true, as_driver: false, name_bn: 'সুমন' })
      expect(call?.[1].body).not.toHaveProperty('nid')
    })
    expect(await screen.findByText(/সুমন/)).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
