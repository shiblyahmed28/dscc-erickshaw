import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { ConfirmDialog } from './ConfirmDialog'

function Host() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button onClick={() => setOpen(true)}>ask</button>
      <ConfirmDialog
        open={open}
        title="Lock"
        confirmLabel="Lock it"
        requireReason
        onCancel={() => setOpen(false)}
        onConfirm={vi.fn()}
      />
    </>
  )
}

it('forgets a cancelled reason, by the button and by Escape (X11, I-63)', async () => {
  const user = userEvent.setup()
  renderWithProviders(<Host />)
  for (const leave of [
    () => user.click(screen.getByRole('button', { name: /^(বাতিল|Cancel)$/ })),
    () => user.keyboard('{Escape}'),
  ]) {
    await user.click(screen.getByText('ask'))
    expect(screen.getByRole('textbox')).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Lock it' })).toBeDisabled()
    await user.type(screen.getByRole('textbox'), 'about another record')
    await leave()
  }
  await user.click(screen.getByText('ask'))
  expect(screen.getByRole('textbox')).toHaveValue('')
})
