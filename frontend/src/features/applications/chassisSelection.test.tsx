import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import type { ChassisMatch } from './api/applicationApi'
import { ChassisReviewBanner } from './components/ChassisReviewBanner'
import { ChassisPicker } from './components/steps/ChassisPicker'
import { VehicleStep } from './components/steps/VehicleStep'
import type { ChassisReview } from './types'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('./components/WizardMode', async (orig) => ({
  ...(await orig<typeof import('./components/WizardMode')>()),
  useWizardMode: () => 'counter',
}))

const match = (over: Partial<ChassisMatch> = {}): ChassisMatch => ({
  id: 'c1',
  chassis_no: 'CH1001',
  motor_no: 'MT1001',
  manufacturer_name_bn: 'একমি',
  manufacturer_name_en: 'Acme',
  model: 'Rider',
  manufacture_year: 2026,
  colour: 'Green',
  passenger_capacity: 4,
  status: 'AVAILABLE',
  selectable: true,
  reason: '',
  ...over,
})

beforeEach(() => mocks.apiFetch.mockReset())

describe('ChassisPicker', () => {
  it('searches only from four characters and lets an available chassis be picked', async () => {
    mocks.apiFetch.mockResolvedValue({ results: [match()], fields_editable: false })
    const onPick = vi.fn()
    renderWithProviders(
      <ChassisPicker applicationId="a1" saving={false} onPick={onPick} onManual={() => {}} />,
    )
    const box = screen.getByLabelText(bn.vehicle.chassis.search)
    await userEvent.type(box, 'ch1')
    expect(mocks.apiFetch).not.toHaveBeenCalled()
    await userEvent.type(box, '0')
    const row = await screen.findByTestId('chassis-c1')
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      expect.stringContaining('/workflow/wizard/chassis/?q=ch10'),
    )
    expect(within(row).getByText(/Rider/)).toBeInTheDocument()
    await userEvent.click(within(row).getByRole('button', { name: bn.vehicle.chassis.use }))
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ id: 'c1' }))
  })

  it('explains why a used, reserved or blocked chassis cannot be picked', async () => {
    mocks.apiFetch.mockResolvedValue({
      results: [
        match({ id: 'u', status: 'USED', selectable: false, reason: 'CHASSIS_USED' }),
        match({ id: 'r', status: 'RESERVED', selectable: false, reason: 'CHASSIS_RESERVED' }),
      ],
      fields_editable: false,
    })
    renderWithProviders(
      <ChassisPicker applicationId="a1" saving={false} onPick={() => {}} onManual={() => {}} />,
    )
    await userEvent.type(screen.getByLabelText(bn.vehicle.chassis.search), 'ch10')
    expect(await screen.findByText(bn.vehicle.chassis.reason.CHASSIS_USED)).toBeInTheDocument()
    expect(screen.getByText(bn.vehicle.chassis.reason.CHASSIS_RESERVED)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bn.vehicle.chassis.use })).toBeNull()
  })

  it('offers manual entry when nothing matches', async () => {
    mocks.apiFetch.mockResolvedValue({ results: [], fields_editable: false })
    const onManual = vi.fn()
    renderWithProviders(
      <ChassisPicker applicationId="a1" saving={false} onPick={() => {}} onManual={onManual} />,
    )
    await userEvent.type(screen.getByLabelText(bn.vehicle.chassis.search), 'zzzz')
    expect(await screen.findByText(bn.vehicle.chassis.none)).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: bn.vehicle.chassis.manual })))
    await userEvent.click(screen.getByRole('button', { name: bn.vehicle.chassis.manual }))
    expect(onManual).toHaveBeenCalled()
  })
})

describe('ChassisReviewBanner', () => {
  const review = (over: Partial<ChassisReview> = {}): ChassisReview => ({
    source: 'MANUAL',
    in_master: false,
    chassis_master_id: null,
    not_in_master: true,
    chassis_no: 'MAN-1',
    motor_no: 'MM-1',
    manufacturer_name_text: 'Local',
    model_name: '',
    body_colour: '',
    manufacture_year: null,
    passenger_capacity: 4,
    edits: [],
    decision: '',
    decision_reason: '',
    needs_decision: false,
    manufacturers: [],
    ...over,
  })

  it('shows a red alert with the typed data when the chassis is not in the master', () => {
    renderWithProviders(<ChassisReviewBanner review={review()} />)
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent(bn.chassisReview.notInMaster)
    expect(alert).toHaveTextContent('MAN-1')
  })

  it('shows what the approver decided, and edits made after selection', () => {
    renderWithProviders(
      <ChassisReviewBanner
        review={review({
          source: 'MASTER',
          in_master: true,
          not_in_master: false,
          decision: 'KEEP_MANUAL',
          decision_reason: 'private import',
          edits: [{ field: 'body_colour', master: 'Green', value: 'Red' }],
        })}
      />,
    )
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText(/private import/)).toBeInTheDocument()
    expect(screen.getByText(bn.chassisReview.edited)).toBeInTheDocument()
    expect(screen.getByText(/Green/)).toBeInTheDocument()
    expect(screen.getByText(/Red/)).toBeInTheDocument()
  })

  it('renders nothing when there is no chassis information', () => {
    const { container } = renderWithProviders(<ChassisReviewBanner review={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('VehicleStep with a picked chassis', () => {
  it('shows everything the chassis record says', () => {
    mocks.apiFetch.mockResolvedValue([])
    renderWithProviders(
      <VehicleStep
        draft={{ type: 'NEW' } as never}
        info={undefined}
        saving={false}
        onChange={() => {}}
        value={{
          mode: 'new',
          chassis_master_id: 'c1',
          fields_editable: false,
          vehicle: {},
          summary: { chassis_no: 'TESTCH0001', motor_no: 'TESTMO0001', capacity: 3 },
          chassis_info: {
            manufacturer_name_bn: 'নমুনা ইলেকট্রিক',
            manufacturer_name_en: 'Sample Electric',
            model: 'T1',
            chassis_no: 'TEST-CH-0001',
            motor_no: 'TEST-MO-0001',
            manufacture_year: 2025,
            colour: 'Red',
            seat_capacity: 4,
            passenger_capacity: 3,
            body_type: 'Closed',
            length_mm: null,
            width_mm: null,
            height_mm: null,
            battery: {
              type: 'LITHIUM_ION',
              count: 2,
              capacity_ah: '100.00',
              voltage_v: null,
              brand: '',
            },
          },
        }}
      />,
    )
    const box = within(screen.getByTestId('chassis-details'))
    for (const text of ['নমুনা ইলেকট্রিক', 'T1', 'TEST-CH-0001', 'Red', 'Closed']) {
      expect(box.getByText(text)).toBeInTheDocument()
    }
    expect(box.getByText('২০২৫')).toBeInTheDocument() // the year, in Bangla digits
    expect(box.getByText('৪')).toBeInTheDocument() // seats with the driver
    expect(box.getByText('৩')).toBeInTheDocument() // passengers
  })
})
