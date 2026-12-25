import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import applications from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import { WizardModeProvider, type WizardMode } from '../WizardMode'
import { ChassisPicker } from './ChassisPicker'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

function show(mode: WizardMode, onPick = vi.fn()) {
  mocks.apiFetch.mockResolvedValue({ results: [], fields_editable: false })
  renderWithProviders(
    <WizardModeProvider value={mode}>
      <ChassisPicker applicationId="a1" saving={false} onPick={onPick} onManual={vi.fn()} />
    </WizardModeProvider>,
  )
}

const c = applications.vehicle.chassis

describe('ChassisPicker (X2.2)', () => {
  it('asks a citizen for the number and the sale code, never a partial search', () => {
    show('citizen')
    expect(screen.getByLabelText(c.claimNumber)).toBeInTheDocument()
    expect(screen.getByLabelText(c.claimCode)).toBeInTheDocument()
    expect(screen.queryByLabelText(c.search)).toBeNull()
  })

  it('posts the number and code in the body and shows the same message for every miss', async () => {
    show('citizen')
    mocks.apiFetch.mockResolvedValue({ found: false, message_bn: 'নিরপেক্ষ বার্তা', message_en: 'x' })
    await userEvent.type(screen.getByLabelText(c.claimNumber), 'ABCD1234')
    await userEvent.type(screen.getByLabelText(c.claimCode), 'WRONG-1')
    await userEvent.click(screen.getByRole('button', { name: c.claimCheck }))
    expect(await screen.findByTestId('chassis-refused')).toHaveTextContent('নিরপেক্ষ বার্তা')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/citizen/chassis/', {
      method: 'POST',
      body: { chassis_no: 'ABCD1234', sale_code: 'WRONG-1' },
    })
    expect(JSON.stringify(mocks.apiFetch.mock.calls)).not.toContain('?') // nothing in a URL
  })

  it('checks with Enter, and an answer goes when the code is typed again', async () => {
    show('citizen')
    mocks.apiFetch.mockResolvedValue({ found: false, message_bn: 'নিরপেক্ষ বার্তা', message_en: 'x' })
    await userEvent.type(screen.getByLabelText(c.claimNumber), 'ABCD1234')
    await userEvent.type(screen.getByLabelText(c.claimCode), 'WRONG-1{Enter}')
    expect(await screen.findByTestId('chassis-refused')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(c.claimCode), '2')
    expect(screen.queryByTestId('chassis-refused')).toBeNull()
  })

  it('hands the chassis and the proof of the check to the form on a match', async () => {
    const onPick = vi.fn()
    show('citizen', onPick)
    mocks.apiFetch.mockResolvedValue({
      found: true,
      chassis_master_id: 'm1',
      claim_token: 'tok',
      manufacturer_name_bn: 'একমি',
      manufacturer_name_en: 'Acme',
      model: 'Rider',
    })
    await userEvent.type(screen.getByLabelText(c.claimNumber), 'ABCD1234')
    await userEvent.click(screen.getByRole('button', { name: c.claimCheck }))
    expect(await screen.findByTestId('chassis-found')).toHaveTextContent('Rider')
    await userEvent.click(screen.getByRole('button', { name: c.use }))
    expect(onPick).toHaveBeenCalledWith({ id: 'm1', claimToken: 'tok' })
  })

  it('keeps the partial search for the counter', () => {
    show('counter')
    expect(screen.getByLabelText(c.search)).toBeInTheDocument()
    expect(screen.queryByLabelText(c.claimCode)).toBeNull()
  })
})
