import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Input } from './input'

/** B-032: a Bangla keyboard types Bangla digits; number fields must still hold a number. */

function Controlled({
  mode,
  seen,
}: {
  mode: 'numeric' | 'decimal' | 'tel' | 'text'
  seen: (v: string) => void
}) {
  const [value, setValue] = useState('')
  return (
    <Input
      aria-label="field"
      inputMode={mode}
      value={value}
      onChange={(e) => {
        seen(e.target.value)
        setValue(e.target.value)
      }}
    />
  )
}

describe('Input', () => {
  it.each(['numeric', 'decimal', 'tel'] as const)(
    'turns Bangla digits into ASCII (%s)',
    async (mode) => {
      const seen = vi.fn()
      render(<Controlled mode={mode} seen={seen} />)
      await userEvent.setup().type(screen.getByLabelText('field'), '০১৭২.৫')
      expect(screen.getByLabelText('field')).toHaveValue('0172.5')
      expect(seen).toHaveBeenLastCalledWith('0172.5')
    },
  )

  it('keeps the cursor where the digit was typed', async () => {
    render(<Controlled mode="numeric" seen={() => {}} />)
    const user = userEvent.setup()
    const field = screen.getByLabelText<HTMLInputElement>('field')
    await user.type(field, '13')
    await user.type(field, '২', { initialSelectionStart: 1, initialSelectionEnd: 1 })
    expect(field).toHaveValue('123')
    expect(field.selectionStart).toBe(2)
  })

  it('leaves a text field as typed', async () => {
    render(<Controlled mode="text" seen={() => {}} />)
    await userEvent.setup().type(screen.getByLabelText('field'), 'বাড়ি ১২')
    expect(screen.getByLabelText('field')).toHaveValue('বাড়ি ১২')
  })
})

it('a number field takes Bangla digits as ASCII (B-049)', () => {
  const insert = vi.fn(() => true)
  document.execCommand = insert
  render(<Input type="number" aria-label="reading" />)
  // jsdom has no `textInput` event, so React builds `onBeforeInput` from the key press
  const code = '১'.charCodeAt(0)
  const sent = fireEvent.keyPress(screen.getByLabelText('reading'), {
    key: '১',
    charCode: code,
    which: code,
  })

  expect(insert).toHaveBeenCalledWith('insertText', false, '1')
  expect(sent).toBe(false) // the Bangla digit itself was stopped
})
