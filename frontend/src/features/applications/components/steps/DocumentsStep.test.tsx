import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { makeDraft } from '../../fixtures'
import { DocumentsStep } from './DocumentsStep'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('DocumentsStep', () => {
  it('lists every required and optional paper with how many scans are in', () => {
    renderWithProviders(
      <DocumentsStep
        draft={makeDraft()}
        value={{
          receipt_no: 'R-9',
          items: [
            { key: 'photo', file_id: 'f1' },
            { key: 'nid_copy', file_id: 'f2' },
          ],
        }}
        info={undefined}
        saving={false}
        onChange={() => undefined}
      />,
    )
    const photo = screen.getByTestId('doc-photo')
    expect(photo).toHaveTextContent('পাসপোর্ট সাইজ ছবি')
    expect(photo).toHaveTextContent('আবশ্যক')
    expect(photo).toHaveTextContent('১টি আপলোড হয়েছে / ২')
    expect(within(screen.getByTestId('doc-fitness_cert')).getByText('ঐচ্ছিক')).toBeInTheDocument()
    // the form fee's receipt was recorded at the sale: the server does not ask for it (X11, I-49)
    expect(within(screen.getByTestId('doc-fee_receipt')).getByText('ঐচ্ছিক')).toBeInTheDocument()
    expect(screen.getByLabelText('কাউন্টারের রসিদ নম্বর')).toHaveValue('R-9')
    expect(screen.getAllByRole('listitem').length).toBeGreaterThanOrEqual(7)
  })

  it('asks only a REGULARISE application for proof that the vehicle on the road is theirs', () => {
    const step = (type: 'NEW' | 'REGULARISE') => (
      <DocumentsStep
        draft={makeDraft([], { type })}
        value={{}}
        info={undefined}
        saving={false}
        onChange={() => undefined}
      />
    )
    const first = renderWithProviders(step('NEW'))
    expect(screen.queryByTestId('doc-vehicle_proof')).not.toBeInTheDocument()
    first.unmount()
    renderWithProviders(step('REGULARISE'))
    expect(screen.getByTestId('doc-vehicle_proof')).toHaveTextContent('আবশ্যক')
  })

  it('removing a scan sends the remaining items and saves at once', async () => {
    const onChange = vi.fn()
    renderWithProviders(
      <DocumentsStep
        draft={makeDraft()}
        value={{ receipt_no: '', items: [{ key: 'nid_copy', file_id: 'f2' }] }}
        info={undefined}
        saving={false}
        onChange={onChange}
      />,
    )
    const user = (await import('@testing-library/user-event')).default
    await user.click(
      within(screen.getByTestId('doc-nid_copy')).getByRole('button', { name: 'সরান' }),
    )
    expect(onChange).toHaveBeenCalledWith({ receipt_no: '', items: [] }, { save: true })
  })
})
