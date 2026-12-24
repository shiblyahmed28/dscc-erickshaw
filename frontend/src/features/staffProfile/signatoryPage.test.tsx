import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import iam from '@/locales/bn/iam.json'
import { renderWithProviders } from '@/test/utils'
import SignatorySettingsPage from './pages/SignatorySettingsPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const signatory = {
  title_bn: 'প্রধান রাজস্ব কর্মকর্তা',
  title_en: 'Chief Revenue Officer',
  office_bn: 'ঢাকা দক্ষিণ সিটি কর্পোরেশন',
  office_en: 'Dhaka South City Corporation',
  plate: null,
  card: null,
  mushak: null,
  licence: null,
}
const user = (id: string, has_signature: boolean) => ({
  id,
  email: `${id}@dscc.local`,
  user_type: 'STAFF',
  full_name_bn: `নাম ${id}`,
  full_name_en: `Name ${id}`,
  has_signature,
})

function serve(users: unknown[]) {
  mocks.apiFetch.mockImplementation((path?: string) =>
    Promise.resolve(path?.startsWith('/iam/signatory') ? signatory : { results: users, count: 0 }),
  )
}

beforeEach(() => mocks.apiFetch.mockReset())

describe('SignatorySettingsPage', () => {
  it('explains how to upload a signature when nobody has one and greys out those without', async () => {
    serve([user('a', false)])
    renderWithProviders(<SignatorySettingsPage />)
    expect(await screen.findByText(iam.signatory.needSignature)).toBeInTheDocument()
    const option = screen.getAllByRole('option', { name: /নাম a/ })[0]
    expect(option).toBeDisabled()
  })

  it('offers a person who has a signature and shows no hint', async () => {
    serve([user('b', true)])
    renderWithProviders(<SignatorySettingsPage />)
    // plate, card, Mushak-6.3 and, from the X3 audit, licences
    expect((await screen.findAllByRole('option', { name: 'নাম b' })).length).toBe(4)
    expect(screen.queryByText(iam.signatory.needSignature)).not.toBeInTheDocument()
  })

  it('offers an officer who is not on the first page of the staff list', async () => {
    mocks.apiFetch.mockImplementation((path?: string) =>
      Promise.resolve(
        path?.startsWith('/iam/signatory')
          ? signatory
          : new URLSearchParams(path?.split('?')[1]).get('page') === '2'
            ? { results: [user('late', true)], count: 101 }
            : { results: Array.from({ length: 100 }, (_, i) => user(`a${i}`, false)), count: 101 },
      ),
    )
    renderWithProviders(<SignatorySettingsPage />)
    expect((await screen.findAllByRole('option', { name: 'নাম late' })).length).toBe(4)
  })
})
