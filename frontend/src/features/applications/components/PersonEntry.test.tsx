import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { PersonEntry } from './PersonEntry'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const notFound = new ApiError({
  status: 404,
  type: 'business_rule',
  code: 'PERSON_NOT_FOUND',
  messageBn: 'নেই',
  messageEn: 'none',
})
const KNOWN = { id: 'p1', name_bn: 'করিম আলী', name_en: 'KARIM ALI', nid: '1987654324567' }

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

async function check(nid: string) {
  await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), nid)
  await userEvent.click(screen.getByRole('button', { name: 'এনআইডি যাচাই করুন' }))
}

describe('PersonEntry', () => {
  it('offers "use this person" for a known NID and returns an existing-person block', async () => {
    mocks.apiFetch.mockResolvedValue(KNOWN)
    const onChange = vi.fn()
    renderWithProviders(<PersonEntry value={undefined} onChange={onChange} />)
    await check('9991234567')
    expect(await screen.findByText('এই ব্যক্তি আগেই নিবন্ধিত')).toBeInTheDocument()
    expect(screen.getByText(/করিম আলী/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'এই ব্যক্তিকে ব্যবহার করুন' }))
    expect(onChange).toHaveBeenCalledWith({ mode: 'existing', person_id: 'p1' })
    // the NID travels in a POST body
    expect(mocks.apiFetch).toHaveBeenCalledWith('/person/persons/lookup/', {
      method: 'POST',
      body: { nid: '9991234567' },
    })
  })

  it('opens the person form for an unknown NID and returns the details with the NID', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      url === '/person/persons/lookup/' ? Promise.reject(notFound) : Promise.resolve([]),
    )
    const onChange = vi.fn()
    renderWithProviders(<PersonEntry value={undefined} onChange={onChange} />)
    await check('৯৯৯১২৩৪৫৬৭')
    expect(await screen.findByText('এই এনআইডির কোনো রেকর্ড নেই: তথ্য লিখুন')).toBeInTheDocument()
    expect(screen.queryByText('ইনি একজন চালক')).toBeNull() // no role toggles: nothing is created here
    await userEvent.type(screen.getByLabelText('নাম (বাংলা)'), 'রহিম উদ্দিন')
    await userEvent.type(screen.getByLabelText('জন্ম তারিখ'), '1990-05-01')
    await userEvent.selectOptions(screen.getByLabelText('লিঙ্গ'), 'MALE')
    await userEvent.click(screen.getByRole('button', { name: 'এই তথ্য ব্যবহার করুন' }))
    expect(onChange).toHaveBeenCalledWith({
      mode: 'new',
      person: expect.objectContaining({
        name_bn: 'রহিম উদ্দিন',
        date_of_birth: '1990-05-01',
        gender: 'MALE',
        nid: '9991234567',
      }),
    })
  })

  it('starts a new person with what was given when the form was sold (X11, I-46)', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      url === '/person/persons/lookup/' ? Promise.reject(notFound) : Promise.resolve([]),
    )
    renderWithProviders(
      <PersonEntry
        value={undefined}
        onChange={vi.fn()}
        prefill={{ name_bn: 'জাহানারা বেগম', mobile: '+8801755512242' }}
      />,
    )
    await check('9991234567')
    expect(await screen.findByLabelText('নাম (বাংলা)')).toHaveValue('জাহানারা বেগম')
    expect(screen.getByLabelText('মোবাইল নম্বর')).toHaveValue('+8801755512242')
  })

  it('shows the chosen person (NID in full) with a way to change', async () => {
    const onChange = vi.fn()
    renderWithProviders(
      <PersonEntry
        value={{
          mode: 'new',
          summary: { name_bn: 'রহিম', name_en: 'RAHIM', nid: '1987654324567', age: 17 },
        }}
        onChange={onChange}
      />,
    )
    expect(screen.getByText('রহিম')).toBeInTheDocument()
    expect(screen.getByText('১৯৮৭৬৫৪৩২৪৫৬৭')).toBeInTheDocument()
    expect(screen.getByText('বয়স ১৭')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'বদলান' }))
    expect(onChange).toHaveBeenCalledWith(null)
  })
})
