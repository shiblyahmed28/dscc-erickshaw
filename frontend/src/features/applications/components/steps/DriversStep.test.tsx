import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { makeDraft } from '../../fixtures'
import { DriversStep } from './DriversStep'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

const draft = makeDraft()

describe('DriversStep', () => {
  it('adds the owner as the day driver, then offers only the shifts that are still free', async () => {
    const onChange = vi.fn()
    const { rerender } = renderWithProviders(
      <DriversStep
        draft={draft}
        value={{ drivers: [] }}
        info={undefined}
        saving={false}
        onChange={onChange}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: 'এই চালককে ব্যবহার করুন' }))
    expect(onChange).toHaveBeenCalledWith(
      { drivers: [{ shift: 'DAY', who: 'owner' }] },
      { save: true },
    )
    rerender(
      <DriversStep
        draft={draft}
        value={{ drivers: [{ shift: 'DAY', who: 'owner' }] }}
        info={undefined}
        saving={false}
        onChange={onChange}
      />,
    )
    const select = screen.getByLabelText('শিফট')
    expect(Array.from((select as HTMLSelectElement).options).map((o) => o.value)).toEqual([
      'NIGHT',
      'FULL',
    ])
    onChange.mockClear()
    await userEvent.click(screen.getByRole('button', { name: 'এই চালককে ব্যবহার করুন' }))
    // the shift is the free one shown in the menu, never the DAY that was already taken
    expect(onChange).toHaveBeenCalledWith(
      {
        drivers: [
          { shift: 'DAY', who: 'owner' },
          { shift: 'NIGHT', who: 'owner' },
        ],
      },
      { save: true },
    )
  })

  it('removes a driver, and offers no more once a full-day driver or two drivers exist', async () => {
    const onChange = vi.fn()
    const two = {
      drivers: [
        { shift: 'DAY', who: 'owner' },
        { shift: 'NIGHT', who: 'owner' },
      ],
    }
    const { rerender } = renderWithProviders(
      <DriversStep draft={draft} value={two} info={undefined} saving={false} onChange={onChange} />,
    )
    expect(screen.queryByRole('region', { name: 'চালক যোগ করুন' })).toBeNull()
    await userEvent.click(screen.getAllByRole('button', { name: 'সরান' })[0]!)
    expect(onChange).toHaveBeenCalledWith(
      { drivers: [{ shift: 'NIGHT', who: 'owner' }] },
      { save: true },
    )
    rerender(
      <DriversStep
        draft={draft}
        value={{ drivers: [{ shift: 'FULL', who: 'owner' }] }}
        info={undefined}
        saving={false}
        onChange={onChange}
      />,
    )
    expect(screen.queryByRole('region', { name: 'চালক যোগ করুন' })).toBeNull()
  })
})
