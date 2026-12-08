import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import PersonCreatePage from './PersonCreatePage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const DETAIL = {
  id: 'p-1',
  name_bn: 'করিম আলী',
  name_en: 'KARIM ALI',
  nid: '1987654324567',
}
const notFound = () =>
  new ApiError({
    status: 404,
    type: 'business_rule',
    code: 'PERSON_NOT_FOUND',
    messageBn: 'নেই',
    messageEn: 'none',
  })

function setup() {
  mocks.me = {
    data: {
      permissions: ['person.create'],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
  return renderWithProviders(
    <Routes>
      <Route path="/persons/new" element={<PersonCreatePage />} />
      <Route path="/persons/:id" element={<p>detail page</p>} />
    </Routes>,
    { route: '/persons/new' },
  )
}
const posts = (path: string) =>
  mocks.apiFetch.mock.calls.filter((c) => c[0] === path && c[1]?.method === 'POST')

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('PersonCreatePage', () => {
  it('needs a valid NID before the check button works', async () => {
    mocks.apiFetch.mockResolvedValue([])
    setup()
    const button = screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' })
    expect(button).toBeDisabled()
    await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), '৯৯৯১২৩৪৫৬৭')
    expect(button).toBeEnabled()
  })

  it('offers "open existing" when the NID is already registered, and no form', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      url === '/person/persons/lookup/' ? Promise.resolve(DETAIL) : Promise.resolve([]),
    )
    setup()
    await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), '৯৯৯১২৩৪৫৬৭')
    await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('এই এনআইডি আগেই নিবন্ধিত')
    expect(alert).toHaveTextContent('করিম আলী')
    expect(alert).toHaveTextContent('১৯৮৭৬৫৪৩২৪৫৬৭')
    expect(within(alert).getByRole('link', { name: 'বিদ্যমান রেকর্ড খুলুন' })).toHaveAttribute(
      'href',
      '/persons/p-1',
    )
    expect(screen.queryByLabelText('নাম (বাংলা)')).toBeNull()
    // the NID goes in a POST body, never in a URL
    expect(posts('/person/persons/lookup/')[0]?.[1].body).toEqual({ nid: '9991234567' })
    expect(mocks.apiFetch.mock.calls.every((c) => !String(c[0]).includes('9991234567'))).toBe(true)
  })

  it('opens the Schedule I form for a new NID and creates the person', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/person/persons/lookup/') return Promise.reject(notFound())
      if (url === '/person/persons/' && init?.method === 'POST')
        return Promise.resolve({ id: 'new-1' })
      return Promise.resolve([])
    })
    setup()
    await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), '9991234567')
    await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
    expect(
      await screen.findByText('এই এনআইডির কোনো রেকর্ড নেই। নিচের তথ্য পূরণ করুন।'),
    ).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }))
    expect(screen.getAllByText('এই ঘরটি পূরণ করতে হবে।').length).toBe(3) // name, DOB, gender
    expect(posts('/person/persons/')).toHaveLength(0)

    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'করিম আলী')
    await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1990-05-01')
    await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'MALE')
    // ADR-X89: a person is not made a driver here; a driving licence application does that
    expect(screen.queryByLabelText('ইনি একজন চালক')).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }))
    await waitFor(() => expect(posts('/person/persons/')).toHaveLength(1))
    const body = posts('/person/persons/')[0]?.[1].body
    expect(body).toMatchObject({
      nid: '9991234567',
      name_bn: 'করিম আলী',
      date_of_birth: '1990-05-01',
      gender: 'MALE',
      as_owner: false,
    })
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('a lost race (409) switches to "open existing" using the id from the server', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/person/persons/lookup/') return Promise.reject(notFound())
      if (url === '/person/persons/' && init?.method === 'POST')
        return Promise.reject(
          new ApiError({
            status: 409,
            type: 'conflict',
            code: 'PERSON_EXISTS',
            messageBn: 'আছে',
            messageEn: 'exists',
            data: { person_id: 'p-9', name_bn: 'সালমা', nid: '1987654321111' },
          }),
        )
      return Promise.resolve([])
    })
    setup()
    await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), '9991234567')
    await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
    await screen.findByLabelText('নাম (বাংলা)')
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'সালমা')
    await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1990-05-01')
    await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'FEMALE')
    await userEvent.click(screen.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }))
    expect(await screen.findByRole('link', { name: 'বিদ্যমান রেকর্ড খুলুন' })).toHaveAttribute(
      'href',
      '/persons/p-9',
    )
  })

  it('editing the NID after a check starts over', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      url === '/person/persons/lookup/' ? Promise.reject(notFound()) : Promise.resolve([]),
    )
    setup()
    const input = screen.getByLabelText('এনআইডি নম্বর')
    await userEvent.type(input, '9991234567')
    await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
    await screen.findByLabelText('নাম (বাংলা)')
    await userEvent.type(input, '8')
    expect(screen.queryByLabelText('নাম (বাংলা)')).toBeNull()
  })
})
