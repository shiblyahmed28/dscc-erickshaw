import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { NidInput } from './NidInput'

function Harness({ onValue }: { onValue: (v: string) => void }) {
  const [v, setV] = useState('')
  return (
    <NidInput
      label="এনআইডি নম্বর"
      value={v}
      onValueChange={(d) => {
        setV(d)
        onValue(d)
      }}
    />
  )
}

describe('NidInput', () => {
  it('turns Bangla digits, spaces and dashes into plain digits before the form sees them', async () => {
    const seen = vi.fn()
    renderWithProviders(<Harness onValue={seen} />)
    await userEvent.type(screen.getByLabelText('এনআইডি নম্বর'), '৯৯৯ ১২৩৪-৫৬৭')
    expect(seen).toHaveBeenLastCalledWith('9991234567')
    expect(screen.getByLabelText('এনআইডি নম্বর')).toHaveValue('9991234567')
  })

  it('shows the digit count and the valid lengths, then accepts 10 digits', async () => {
    renderWithProviders(<Harness onValue={() => undefined} />)
    const input = screen.getByLabelText('এনআইডি নম্বর')
    await userEvent.type(input, '99912')
    expect(screen.getByText(/৫ অঙ্ক লেখা হয়েছে.*১০, ১৩ বা ১৭/)).toBeInTheDocument()
    await userEvent.type(input, '34567')
    expect(screen.getByText('১০ অঙ্ক: ফরম্যাট ঠিক আছে।')).toBeInTheDocument()
  })

  it('complains on blur when the length cannot be valid', async () => {
    renderWithProviders(<Harness onValue={() => undefined} />)
    const input = screen.getByLabelText('এনআইডি নম্বর')
    await userEvent.type(input, '12345')
    await userEvent.tab()
    expect(await screen.findByRole('alert')).toHaveTextContent('১০, ১৩ বা ১৭ অঙ্ক')
    expect(input).toHaveAttribute('aria-invalid', 'true')
  })

  it('never offers browser autofill', () => {
    renderWithProviders(<Harness onValue={() => undefined} />)
    expect(screen.getByLabelText('এনআইডি নম্বর')).toHaveAttribute('autocomplete', 'off')
  })
})
