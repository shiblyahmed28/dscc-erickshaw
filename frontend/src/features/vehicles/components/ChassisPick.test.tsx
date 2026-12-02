import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Chassis } from '@/features/chassis/types'
import { renderWithProviders } from '@/test/utils'
import { ChassisPick } from './ChassisPick'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const row = (id: string, no: string, approval: string) => ({
  id,
  chassis_no: no,
  motor_no: `${no}-M`,
  model: 'S4',
  manufacturer_name_bn: 'একমি',
  manufacturer_name_en: 'Acme',
  approval_status: approval,
})

describe('ChassisPick (X2 audit: a new vehicle picks its chassis)', () => {
  beforeEach(() => {
    mocks.apiFetch.mockReset()
    mocks.apiFetch.mockResolvedValue({
      count: 2,
      results: [row('c1', 'CH-1', 'APPROVED'), row('c2', 'CH-2', 'SUBMITTED')],
    })
  })

  it('lists only approved chassis, asks only for free ones and picks one', async () => {
    const onPick = vi.fn()
    renderWithProviders(<ChassisPick picked={null} onPick={onPick} />)
    await userEvent.click(await screen.findByRole('button', { name: /CH-1/ }))
    expect(screen.queryByRole('button', { name: /CH-2/ })).toBeNull()
    expect(String(mocks.apiFetch.mock.calls[0]?.[0])).toContain('status=AVAILABLE')
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ id: 'c1' }))
  })

  it('shows the picked chassis and lets the officer choose another', async () => {
    const onPick = vi.fn()
    const picked = row('c1', 'CH-1', 'APPROVED') as unknown as Chassis
    renderWithProviders(<ChassisPick picked={picked} onPick={onPick} />)
    expect(await screen.findByTestId('chassis-picked')).toHaveTextContent('CH-1')
    await userEvent.click(screen.getByRole('button', { name: 'অন্যটি বাছুন' }))
    expect(onPick).toHaveBeenCalledWith(null)
  })
})
