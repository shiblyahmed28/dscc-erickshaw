import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import applications from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import { WizardModeProvider, type WizardMode } from '../WizardMode'
import { ChassisPicker } from './ChassisPicker'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const c = applications.vehicle.chassis
const m = applications.vehicle.manual

interface Policy {
  saleCode?: boolean
  manual?: boolean
}

/** Routes the calls the chassis step makes: the policy, the citizen's check, the counter search. */
function route({ saleCode = true, manual = false }: Policy) {
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url === '/citizen/chassis-policy/')
      return Promise.resolve({
        sale_code_required: saleCode,
        manual_allowed: manual,
        makers: ['বাংলা মোটরস'],
      })
    if (url === '/citizen/chassis/')
      return Promise.resolve({ found: false, message_bn: 'নিরপেক্ষ বার্তা', message_en: 'x' })
    return Promise.resolve({ results: [], fields_editable: false, manual_allowed: manual })
  })
}

function show(mode: WizardMode, policy: Policy, onManual = vi.fn()) {
  route(policy)
  renderWithProviders(
    <WizardModeProvider value={mode}>
      <ChassisPicker applicationId="a1" saving={false} onPick={vi.fn()} onManual={onManual} />
    </WizardModeProvider>,
  )
  return onManual
}

beforeEach(() => mocks.apiFetch.mockReset())

describe('the chassis step with the protections switched (X16)', () => {
  it('asks a citizen for the sale code while it is protected', async () => {
    show('citizen', { saleCode: true })
    expect(await screen.findByLabelText(c.claimCode)).toBeInTheDocument()
  })

  it('draws the simpler step, the number only, when the sale code is off', async () => {
    show('citizen', { saleCode: false })
    expect(await screen.findByLabelText(c.claimNumber)).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.queryByLabelText(c.claimCode)).toBeNull())
  })

  it('offers the typed chassis to a citizen only when DSCC allows it', async () => {
    show('citizen', { saleCode: false, manual: false })
    await userEvent.type(await screen.findByLabelText(c.claimNumber), 'NEW12345')
    await userEvent.click(screen.getByRole('button', { name: c.claimCheck }))
    expect(await screen.findByTestId('chassis-refused')).toBeInTheDocument()
    expect(screen.queryByTestId('manual-chassis-offer')).toBeNull()
  })

  it('lets a citizen type a chassis the master lacks and hands it to the form', async () => {
    const onManual = show('citizen', { manual: true })
    await userEvent.type(await screen.findByLabelText(c.claimNumber), 'NEW12345')
    await userEvent.click(screen.getByRole('button', { name: c.claimCheck }))
    await userEvent.click(await screen.findByRole('button', { name: m.open }))
    const form = within(screen.getByTestId('manual-chassis-form'))
    expect(form.getByLabelText(m.chassisNo)).toHaveValue('NEW12345') // carried over
    // the makers the system knows are offered while typing; another name may be typed
    const offered = (form.getByLabelText(m.maker) as HTMLInputElement).list
    expect(Array.from(offered?.options ?? [], (o) => o.value)).toEqual(['বাংলা মোটরস'])
    await userEvent.type(form.getByLabelText(m.motorNo), 'MOT-1')
    await userEvent.type(form.getByLabelText(m.maker), 'Local Maker')
    await userEvent.type(form.getByLabelText(m.model), 'LM-1')
    await userEvent.type(form.getByLabelText(m.colour), 'Blue')
    await userEvent.type(form.getByLabelText(m.year), '2026')
    expect(screen.getByRole('button', { name: m.use })).toBeEnabled() // the seats default to 4
    await userEvent.click(screen.getByRole('button', { name: m.use }))
    expect(onManual).toHaveBeenCalledWith({
      chassis_no: 'NEW12345',
      motor_no: 'MOT-1',
      manufacturer_name_text: 'Local Maker',
      model_name_text: 'LM-1',
      body_colour: 'Blue',
      manufacture_year: '2026',
      passenger_capacity: '4',
    })
  })

  it('does not enable the typed chassis until every field is filled', async () => {
    show('citizen', { manual: true })
    await userEvent.type(await screen.findByLabelText(c.claimNumber), 'NEW12345')
    await userEvent.click(screen.getByRole('button', { name: c.claimCheck }))
    await userEvent.click(await screen.findByRole('button', { name: m.open }))
    expect(screen.getByRole('button', { name: m.use })).toBeDisabled()
  })

  it('offers the typed chassis at the counter only when a search finds nothing and DSCC allows', async () => {
    show('counter', { manual: true })
    await userEvent.type(screen.getByLabelText(c.search), 'ZZZZ1')
    expect(await screen.findByTestId('manual-chassis-offer')).toBeInTheDocument()
  })

  it('offers it beside similar numbers, but not once the exact number is known', async () => {
    show('counter', { manual: true })
    const hit = {
      id: 'c1',
      chassis_no: 'ZZZZ12',
      motor_no: 'M1',
      manufacturer_name_bn: 'ক',
      manufacturer_name_en: 'K',
      model: '',
      manufacture_year: null,
      colour: '',
      passenger_capacity: 4,
      status: 'AVAILABLE',
      selectable: false,
      reason: 'CHASSIS_NOT_APPROVED',
      approval_status: 'REJECTED',
      sold: false,
      buyer: null,
      registered: false,
      vehicle_id: null,
      frozen: false,
    }
    mocks.apiFetch.mockResolvedValue({ results: [hit], manual_allowed: true })
    await userEvent.type(screen.getByLabelText(c.search), 'ZZZZ-1')
    expect(await screen.findByTestId('chassis-c1')).toBeInTheDocument()
    expect(screen.getByTestId('manual-chassis-offer')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(c.search), '2')
    await vi.waitFor(() => expect(screen.queryByTestId('manual-chassis-offer')).toBeNull())
    expect(await screen.findByTestId('chassis-c1')).toBeInTheDocument()
    expect(screen.queryByTestId('manual-chassis-offer')).toBeNull()
  })

  it('does not offer it at the counter while the setting is off', async () => {
    show('counter', { manual: false })
    await userEvent.type(screen.getByLabelText(c.search), 'ZZZZ1')
    expect(await screen.findByText(c.none)).toBeInTheDocument()
    expect(screen.queryByTestId('manual-chassis-offer')).toBeNull()
  })

  it('keeps what was typed by hand when it is changed (B-118)', async () => {
    const typed = {
      chassis_no: 'OLD777',
      motor_no: 'M777',
      manufacturer_name_text: 'Workshop',
      model_name_text: 'Local',
      body_colour: 'Red',
      manufacture_year: '2031',
      passenger_capacity: '4',
    }
    route({ manual: true })
    const onManual = vi.fn()
    renderWithProviders(
      <WizardModeProvider value="citizen">
        <ChassisPicker
          applicationId="a1"
          typed={typed}
          saving={false}
          onPick={vi.fn()}
          onManual={onManual}
        />
      </WizardModeProvider>,
    )
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: c.claimCheck }))
    const year = await screen.findByLabelText(m.year)
    await user.clear(year)
    await user.type(year, '2024')
    await user.click(screen.getByRole('button', { name: m.use }))
    expect(onManual).toHaveBeenCalledWith({ ...typed, manufacture_year: '2024' })
  })
})
