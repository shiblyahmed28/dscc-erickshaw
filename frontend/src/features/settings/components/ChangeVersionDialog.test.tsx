import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import type { Plan } from '../types'
import { ChangeVersionDialog } from './ChangeVersionDialog'

const PLAN: Plan = {
  kind: 'change',
  effective_from: '2026-12-01',
  effective_to: null,
  adjusts: [
    {
      id: 'a',
      effective_from: '2026-10-29',
      old_effective_to: null,
      new_effective_to: '2026-12-01',
    },
  ],
  deletes: null,
  back_dated: false,
  open_deadlines: [],
}

function setup(over: Partial<React.ComponentProps<typeof ChangeVersionDialog>> = {}) {
  const preview = vi.fn().mockResolvedValue(PLAN)
  const submit = vi.fn().mockResolvedValue({})
  const onClose = vi.fn()
  renderWithProviders(
    <ChangeVersionDialog
      open
      title="Change"
      initialDate="2026-12-01"
      isSuperAdmin={false}
      valueValid
      preview={preview}
      submit={submit}
      successMessage="Saved"
      onClose={onClose}
      {...over}
    >
      <p>value inputs</p>
    </ChangeVersionDialog>,
  )
  return { preview, submit, onClose }
}

async function fill(reference = 'Notice 1', reason = 'Because') {
  if (reference) await userEvent.type(screen.getByLabelText('গেজেট / অনুমোদনের সূত্র'), reference)
  if (reason) await userEvent.type(screen.getByLabelText('কারণ'), reason)
}

describe('ChangeVersionDialog', () => {
  it('needs a reference and a reason before it asks the server anything', async () => {
    const { preview } = setup()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(screen.getByText('সূত্র লিখুন')).toBeInTheDocument()
    expect(screen.getByText('কারণ লিখুন')).toBeInTheDocument()
    expect(preview).not.toHaveBeenCalled()
  })

  it('refuses an invalid value', async () => {
    const { preview } = setup({ valueValid: false })
    await fill()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(screen.getByText('সঠিক মান দিন')).toBeInTheDocument()
    expect(preview).not.toHaveBeenCalled()
  })

  it('shows the dry-run summary first, saves only after the confirmation', async () => {
    const { preview, submit, onClose } = setup()
    await fill()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(preview).toHaveBeenCalledWith({
      effective_from: '2026-12-01',
      gazette_ref: 'Notice 1',
      reason: 'Because',
    })
    const plan = await screen.findByRole('region', { name: 'কী বদলাবে' })
    expect(within(plan).getByText(/নতুন সংস্করণ ১ ডিসেম্বর ২০২৬ থেকে শুরু হবে/)).toBeInTheDocument()
    expect(
      within(plan).getByText(/২৯ অক্টোবর ২০২৬ থেকে চলা সংস্করণ ১ ডিসেম্বর ২০২৬ তারিখে শেষ হবে/),
    ).toBeInTheDocument()
    expect(within(plan).getByText(/খোলা সময়সীমা সরবে: নেই/)).toBeInTheDocument()
    expect(submit).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'নিশ্চিত করে সংরক্ষণ' }))
    await waitFor(() => expect(submit).toHaveBeenCalledOnce())
    expect(onClose).toHaveBeenCalled()
  })

  it('can go back from the summary to the form', async () => {
    const { submit } = setup()
    await fill()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    await userEvent.click(await screen.findByRole('button', { name: 'পিছনে' }))
    expect(screen.getByLabelText('কারণ')).toHaveValue('Because')
    expect(submit).not.toHaveBeenCalled()
  })

  it('warns when the change goes back in time', async () => {
    setup({
      isSuperAdmin: true,
      preview: vi
        .fn()
        .mockResolvedValue({ ...PLAN, back_dated: true, effective_from: '2026-11-01' }),
    })
    await fill()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(await screen.findByText(/অতীত বদলে দেয়; শুধু সুপার অ্যাডমিন পারেন/)).toBeInTheDocument()
  })

  it('shows the server message when the check or the save fails', async () => {
    const refused = new ApiError({
      status: 422,
      type: 'business_rule',
      code: 'VERSION_START_EXISTS',
      messageBn: 'এই তারিখে সংস্করণ আছে।',
      messageEn: 'exists',
    })
    const { submit } = setup({ preview: vi.fn().mockRejectedValue(refused) })
    await fill()
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(await screen.findByText('এই তারিখে সংস্করণ আছে।')).toBeInTheDocument()
    expect(submit).not.toHaveBeenCalled()
  })

  it('only a super administrator can pick a past date', () => {
    setup()
    expect(screen.getByLabelText('কার্যকর হবে')).toHaveAttribute('min')
    expect(screen.getByText(/শুধু সুপার অ্যাডমিন অতীতের তারিখ বাছাই করতে পারেন/)).toBeInTheDocument()
  })

  it('a super administrator has no minimum date', () => {
    setup({ isSuperAdmin: true })
    expect(screen.getByLabelText('কার্যকর হবে')).not.toHaveAttribute('min')
  })
})
