import { describe, expect, it, vi, beforeEach } from 'vitest'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { renderWithProviders } from '@/test/utils'
import ChecklistPage from './pages/ChecklistPage'
import type { Checklist } from './types'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const v1: Checklist = {
  id: 'c1',
  version: 'v1',
  effective_from: '2026-10-29',
  effective_to: null,
  approved_ref: '',
  items: [
    {
      code: 'BRAKES',
      name_bn: 'ব্রেক ব্যবস্থা',
      name_en: 'Brake system',
      criteria_bn: '',
      criteria_en: '',
      is_mandatory: true,
      sort_order: 1,
      measure_unit: '',
      limit_rule: '',
      limit: null,
    },
  ],
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
    Promise.resolve(init?.method === 'POST' ? { ...v1, id: 'c2', version: 'v2' } : [v1]),
  )
})

function open() {
  return renderWithProviders(
    <Routes>
      <Route path="/police/checklist" element={<ChecklistPage />} />
    </Routes>,
    { route: '/police/checklist' },
  )
}

describe('Checklist page', () => {
  it('shows the version in force with its items', async () => {
    open()
    const box = await screen.findByTestId('checklist-v1')
    expect(box).toHaveTextContent('ব্রেক ব্যবস্থা')
    expect(box).toHaveTextContent('চালু আছে')
  })

  it('publishes a new version copied from the current one, only when it is complete', async () => {
    const user = userEvent.setup()
    open()
    await screen.findByTestId('checklist-v1')
    await user.click(screen.getByRole('button', { name: 'নতুন সংস্করণ' }))
    const publish = screen.getByRole('button', { name: 'এই সংস্করণ প্রকাশ করুন' })
    expect(publish).toBeDisabled()
    const form = screen.getByRole('region', { name: 'নতুন সংস্করণ' })
    await user.type(within(form).getByLabelText('সংস্করণের নাম'), 'v2')
    await user.type(within(form).getByLabelText('চালুর তারিখ'), '2027-01-01')
    expect(publish).toBeEnabled()
    await user.click(publish)
    await waitFor(() => {
      const post = mocks.apiFetch.mock.calls.find((c) => c[1]?.method === 'POST')
      expect(post?.[0]).toBe('/compliance/checklists/')
      expect(post?.[1].body).toMatchObject({
        version: 'v2',
        effective_from: '2027-01-01',
        items: [{ code: 'BRAKES', is_mandatory: true }],
      })
    })
  })
})
