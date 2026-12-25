import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { addressProblems, EMPTY_ADDRESS, readAddress, writeAddress } from './address'
import { AddressFields } from './AddressFields'
import type { AddressValue } from './address'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const AREA = {
  id: 'a1',
  name_bn: 'ধানমন্ডি',
  name_en: 'Dhanmondi',
  ward: 'w15',
  ward_number: 15,
  op_zone: 'z1',
  op_zone_code: 'PURPLE',
  colour_hex: '#6B3FA0',
}
const WARDS = [
  {
    id: 'w15',
    number: 15,
    name_bn: 'ওয়ার্ড ১৫',
    name_en: 'Ward 15',
    op_zone: 'z1',
    op_zone_code: 'PURPLE',
    colour_hex: '#6B3FA0',
  },
  {
    id: 'w16',
    number: 16,
    name_bn: 'ওয়ার্ড ১৬',
    name_en: 'Ward 16',
    op_zone: 'z2',
    op_zone_code: 'GREEN',
    colour_hex: '#1B7F4B',
  },
]

function Harness({
  outside = false,
  onValue,
}: {
  outside?: boolean
  onValue?: (v: AddressValue) => void
}) {
  const [v, setV] = useState<AddressValue>(EMPTY_ADDRESS)
  return (
    <AddressFields
      legend="Present address"
      value={v}
      allowOutside={outside}
      onChange={(n) => {
        setV(n)
        onValue?.(n)
      }}
    />
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.startsWith('/geo/lookup/wards/')) return Promise.resolve(WARDS)
    if (url.startsWith('/geo/lookup/areas/')) return Promise.resolve([AREA])
    return Promise.resolve([])
  })
})

describe('AddressFields', () => {
  it('searches areas, fills the ward with the area ward and shows the zone', async () => {
    const seen: AddressValue[] = []
    renderWithProviders(<Harness onValue={(v) => seen.push(v)} />)
    const box = screen.getByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/)
    await userEvent.type(box, 'dhan')
    const option = await screen.findByRole('option', { name: /ধানমন্ডি|Dhanmondi/ })
    await userEvent.click(option)
    expect(seen.at(-1)).toMatchObject({ area: 'a1', ward: 'w15' })
    expect(await screen.findByTestId('address-zone')).toHaveTextContent('PURPLE')
  })

  it('has a Full address box for the Bangla house, road and block', async () => {
    const seen: AddressValue[] = []
    renderWithProviders(<Harness onValue={(v) => seen.push(v)} />)
    const line = screen.getByLabelText(/পূর্ণ ঠিকানা|Full address/)
    await userEvent.type(line, 'বাড়ি ১২')
    expect(seen.at(-1)).toMatchObject({ address_line: 'বাড়ি ১২' })
  })

  it('opens the whole list without typing, with "Other" always at its foot', async () => {
    const many = Array.from({ length: 300 }, (_, i) => ({
      ...AREA,
      id: `m${i}`,
      name_bn: `এলাকা ${i}`,
      name_en: `Area ${i}`,
    }))
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url.startsWith('/geo/lookup/areas/') ? many : WARDS),
    )
    renderWithProviders(<Harness />)
    await userEvent.click(screen.getByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/))
    const list = await screen.findByRole('listbox')
    await waitFor(() => expect(within(list).getAllByRole('option')).toHaveLength(301))
    expect(within(list).getAllByRole('option').at(-1)).toHaveClass('sticky')
  })

  it('works from the keyboard: arrows and Enter pick an option', async () => {
    const seen: AddressValue[] = []
    renderWithProviders(<Harness onValue={(v) => seen.push(v)} />)
    const box = screen.getByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/)
    await userEvent.type(box, 'dh')
    await screen.findByRole('option', { name: /ধানমন্ডি|Dhanmondi/ })
    await userEvent.keyboard('{Enter}')
    expect(seen.at(-1)?.area).toBe('a1')
  })

  it('warns when the ward is changed and keeps the area zone', async () => {
    renderWithProviders(<Harness />)
    await userEvent.type(screen.getByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/), 'dhan')
    await userEvent.click(await screen.findByRole('option', { name: /ধানমন্ডি|Dhanmondi/ }))
    await waitFor(() => expect(screen.getAllByRole('option').length).toBeGreaterThan(1))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: /ওয়ার্ড|Ward/ }), 'w16')
    expect(await screen.findByRole('status')).toBeInTheDocument()
    expect(screen.getByTestId('address-zone')).toHaveTextContent('PURPLE')
  })

  it('"Other" lets the person type an area and needs a ward', async () => {
    const seen: AddressValue[] = []
    renderWithProviders(<Harness onValue={(v) => seen.push(v)} />)
    await userEvent.type(screen.getByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/), 'zzz')
    const list = await screen.findByRole('listbox')
    await userEvent.click(within(list).getAllByRole('option').at(-1) as HTMLElement)
    const name = screen.getByPlaceholderText(/এলাকার নাম|Area name/)
    await userEvent.type(name, 'Nobo')
    expect(seen.at(-1)).toMatchObject({ area: null, area_other_text: 'zzzNobo' })
    expect(addressProblems(seen.at(-1) as AddressValue, { inside: true })).toEqual(['ward'])
  })

  it('a permanent address can be outside the city: no area or ward, free text', async () => {
    const seen: AddressValue[] = []
    renderWithProviders(<Harness outside onValue={(v) => seen.push(v)} />)
    await userEvent.click(screen.getByRole('checkbox'))
    expect(
      screen.queryByPlaceholderText(/এলাকার নাম লিখুন|Type the area name/),
    ).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/জেলা|District/), 'Cumilla')
    expect(seen.at(-1)).toMatchObject({ is_outside_dscc: true, outside_text: 'Cumilla' })
  })
})

describe('address helpers', () => {
  it('round-trips a block through the API keys', () => {
    const v: AddressValue = { ...EMPTY_ADDRESS, area: 'a1', ward: 'w15', address_line: 'House 4' }
    const body = writeAddress('present', v, false)
    expect(body).toMatchObject({
      present_area: 'a1',
      present_ward: 'w15',
      present_address_line: 'House 4',
    })
    expect(body).not.toHaveProperty('present_is_outside_dscc')
    expect(readAddress(body, 'present')).toEqual(v)
  })

  it('outside blocks drop area and ward; problems are reported', () => {
    const out = writeAddress(
      'permanent',
      { ...EMPTY_ADDRESS, area: 'a1', is_outside_dscc: true, outside_text: 'Cumilla' },
      true,
    )
    expect(out).toMatchObject({
      permanent_area: null,
      permanent_is_outside_dscc: true,
      permanent_outside_text: 'Cumilla',
    })
    expect(addressProblems(EMPTY_ADDRESS, { inside: true })).toEqual(['area'])
    expect(addressProblems(EMPTY_ADDRESS, { inside: false })).toEqual([])
    expect(addressProblems({ ...EMPTY_ADDRESS, is_outside_dscc: true }, { inside: false })).toEqual(
      ['outside'],
    )
  })
})
