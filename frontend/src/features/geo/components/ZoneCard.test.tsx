import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import type { OpZone } from '../types'
import { ZoneCard } from './ZoneCard'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ZONE = {
  id: 'z3',
  code: 'Z3',
  area_code_bn: 'গ',
  area_code_en: 'GA',
  name_bn: 'পূর্ব অঞ্চল',
  name_en: 'East zone',
  colour_name_bn: 'বেগুনি',
  colour_name_en: 'Purple',
  colour_hex: '#7B4BC4',
  colour_print_code: '',
  quota: null,
  quota_approval_ref: '',
  effective_from: null,
  effective_to: null,
  is_active: true,
  is_sample: true,
  zone_number: 3,
  ward_count: 13,
} as unknown as OpZone

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue(ZONE)
  mocks.me = {
    data: {
      permissions: ['settings.geo_manage'],
      scopes: {},
      all_scope_codes: ['settings.geo_manage'],
    },
    isError: false,
  }
})

const colourInput = () => screen.getByLabelText('রঙের কোড (#RRGGBB)')

describe('ZoneCard', () => {
  it('shows the zone with its sample badge, ward count and contrast', () => {
    renderWithProviders(<ZoneCard zone={ZONE} />)
    expect(screen.getByText('নমুনা')).toBeInTheDocument()
    expect(screen.getByText('১৩টি ওয়ার্ড')).toBeInTheDocument()
    expect(screen.getByTestId('contrast')).toHaveTextContent('৫.৭৬')
    expect(screen.getByText(/স্পষ্ট/)).toBeInTheDocument()
  })

  it('warns about a light colour with the ratio but leaves the decision to the server', async () => {
    renderWithProviders(<ZoneCard zone={ZONE} />)
    await userEvent.clear(colourInput())
    await userEvent.type(colourInput(), '#FFF3A0')
    expect(screen.getByText(/রংটি বেশি হালকা/)).toBeInTheDocument()
    expect(
      Number(
        screen
          .getByTestId('contrast')
          .textContent?.match(/[\d.০-৯]+/)?.[0]
          .replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d))),
      ),
    ).toBeLessThan(4.5)
  })

  it('shows the server refusal (with its ratio) when a light colour is saved', async () => {
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 422,
        type: 'business_rule',
        code: 'COLOUR_LOW_CONTRAST',
        messageBn: 'রংটি স্পষ্ট নয় (১.১২:১)',
        messageEn: 'Not legible (1.12:1)',
      }),
    )
    renderWithProviders(<ZoneCard zone={ZONE} />)
    await userEvent.clear(colourInput())
    await userEvent.type(colourInput(), '#FFF3A0')
    await userEvent.click(screen.getByRole('button', { name: 'অঞ্চল সংরক্ষণ' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('১.১২:১')
  })

  it('sends only the changed fields, and the approval reference together with a quota change', async () => {
    renderWithProviders(<ZoneCard zone={ZONE} />)
    await userEvent.clear(colourInput())
    await userEvent.type(colourInput(), '#4B2A8C')
    await userEvent.type(screen.getByLabelText('কোটা (খালি = সীমা নেই)'), '500')
    await userEvent.type(screen.getByLabelText('সরকারি অনুমোদনের সূত্র'), 'Letter 5')
    await userEvent.click(screen.getByRole('button', { name: 'অঞ্চল সংরক্ষণ' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/geo/op-zones/z3/', {
      method: 'PATCH',
      body: { colour_hex: '#4B2A8C', quota: 500, quota_approval_ref: 'Letter 5' },
    })
  })

  it('edits the zone number and the plate letters, sending only what changed', async () => {
    renderWithProviders(<ZoneCard zone={ZONE} />)
    expect(screen.getByLabelText('অঞ্চল নম্বর (১-৪)')).toHaveValue(3)
    await userEvent.clear(screen.getByLabelText('অঞ্চল নম্বর (১-৪)'))
    await userEvent.type(screen.getByLabelText('অঞ্চল নম্বর (১-৪)'), '4')
    await userEvent.clear(screen.getByLabelText('প্লেটের অক্ষর (ইংরেজি)'))
    await userEvent.type(screen.getByLabelText('প্লেটের অক্ষর (ইংরেজি)'), 'GHA')
    await userEvent.click(screen.getByRole('button', { name: 'অঞ্চল সংরক্ষণ' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/geo/op-zones/z3/', {
      method: 'PATCH',
      body: { area_code_en: 'GHA', zone_number: 4 },
    })
  })

  it('hides the save button from users who cannot manage geography', () => {
    mocks.me = {
      data: { permissions: ['page.settings'], scopes: {}, all_scope_codes: ['page.settings'] },
      isError: false,
    }
    renderWithProviders(<ZoneCard zone={ZONE} />)
    expect(screen.queryByRole('button', { name: 'অঞ্চল সংরক্ষণ' })).toBeNull()
  })
})
