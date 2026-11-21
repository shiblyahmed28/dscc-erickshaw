import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { GlobalSearch } from './GlobalSearch'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const RESULT = {
  persons: [
    {
      id: 'p1',
      name_bn: 'করিম মিয়া',
      name_en: 'KARIM MIA',
      nid_masked: '•••••• 4567',
      owner_no: 'OWN-1',
      driver_no: null,
      link: '/owners/p1',
    },
  ],
  vehicles: [
    {
      id: 'v1',
      chassis_no: 'CH-77',
      motor_no: 'MT-77',
      status: 'DRAFT',
      zone: 'Z9',
      link: '/vehicles/v1',
    },
  ],
  applications: [],
}

function setup() {
  return renderWithProviders(
    <>
      <GlobalSearch />
      <Routes>
        <Route path="/" element={<p>home</p>} />
        <Route path="/owners/:id" element={<p>owner page</p>} />
        <Route path="/vehicles/:id" element={<p>vehicle page</p>} />
      </Routes>
    </>,
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue(RESULT)
})

describe('GlobalSearch', () => {
  it('opens with Ctrl+K and asks for at least three characters', async () => {
    setup()
    await userEvent.keyboard('{Control>}k{/Control}')
    const box = await screen.findByRole('combobox', { name: 'সর্বত্র অনুসন্ধান' })
    expect(box).toHaveFocus()
    expect(screen.getByRole('status')).toHaveTextContent('কমপক্ষে ৩টি অক্ষর')
    await userEvent.type(box, 'ka')
    await new Promise((r) => setTimeout(r, 350))
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('groups results, moves with the arrow keys and opens the chosen one with Enter', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: 'সর্বত্র অনুসন্ধান' }))
    await userEvent.type(await screen.findByRole('combobox'), 'karim')
    const options = await screen.findAllByRole('option')
    expect(options).toHaveLength(2)
    expect(screen.getByText('ব্যক্তি')).toBeInTheDocument()
    expect(screen.getByText('ই-রিকশা')).toBeInTheDocument()
    expect(options[0]).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{ArrowDown}')
    expect(screen.getAllByRole('option')[1]).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{Enter}')
    expect(await screen.findByText('vehicle page')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/search/?q=karim')
  })

  it('sends a full NID in the request body, never in the address', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: 'সর্বত্র অনুসন্ধান' }))
    await userEvent.type(await screen.findByRole('combobox'), '৯৯৯১২৩৪৫৬৭')
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/search/',
        expect.objectContaining({ method: 'POST', body: { q: '9991234567' } }),
      ),
    )
    const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    expect(urls.every((u) => !u.includes('999'))).toBe(true)
  })

  it('says when nothing matches', async () => {
    mocks.apiFetch.mockResolvedValue({ persons: [], vehicles: [], applications: [] })
    setup()
    await userEvent.click(screen.getByRole('button', { name: 'সর্বত্র অনুসন্ধান' }))
    await userEvent.type(await screen.findByRole('combobox'), 'nobody')
    expect(await screen.findByText('কিছু পাওয়া যায়নি।')).toBeInTheDocument()
  })
})
