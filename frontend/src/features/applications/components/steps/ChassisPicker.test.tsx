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

function show(mode: WizardMode) {
  mocks.apiFetch.mockResolvedValue({ results: [], fields_editable: false })
  renderWithProviders(
    <WizardModeProvider value={mode}>
      <ChassisPicker applicationId="a1" saving={false} onPick={vi.fn()} onManual={vi.fn()} />
    </WizardModeProvider>,
  )
}

describe('ChassisPicker (X1.1 review)', () => {
  it('asks a citizen for the whole chassis number', async () => {
    show('citizen')
    const box = screen.getByLabelText(applications.vehicle.chassis.searchFull)
    await userEvent.type(box, 'ABCD1234')
    expect(await screen.findByText(applications.vehicle.chassis.noneFull)).toBeInTheDocument()
    expect(screen.queryByText(applications.vehicle.chassis.searchHint)).toBeNull()
  })

  it('keeps the partial search for the counter', () => {
    show('counter')
    expect(screen.getByLabelText(applications.vehicle.chassis.search)).toBeInTheDocument()
  })
})
