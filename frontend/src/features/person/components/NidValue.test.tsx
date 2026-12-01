import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { NidValue } from './NidValue'

describe('NidValue (X2.1: no masking)', () => {
  it('shows the full NID at once, with no reveal step', () => {
    renderWithProviders(<NidValue nid="1987654321098" />)
    expect(screen.getByTestId('nid-value')).toHaveTextContent('১৯৮৭৬৫৪৩২১০৯৮')
    expect(screen.queryByText(/•/)).toBeNull()
  })

  it('copies the number in ASCII digits', async () => {
    const user = userEvent.setup()
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    renderWithProviders(<NidValue nid="1987654321098" />)
    await user.click(screen.getByRole('button', { name: 'কপি' }))
    await waitFor(() => expect(writeText).toHaveBeenCalledWith('1987654321098'))
    expect(await screen.findByText('কপি হয়েছে')).toBeInTheDocument()
  })

  it('says so when no NID is recorded', () => {
    renderWithProviders(<NidValue nid="" />)
    expect(screen.getByText('এনআইডি নথিভুক্ত নেই')).toBeInTheDocument()
    expect(screen.queryByRole('button')).toBeNull()
  })
})
