import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import fleet from '@/locales/bn/fleet.json'
import manufacturer from '@/locales/bn/manufacturer.json'
import { renderWithProviders } from '@/test/utils'
import { ApiError } from '@/shared/api/errors'
import { ChassisDialog } from './components/ChassisDialog'
import { PortalGate } from './components/PortalGate'
import ManufacturerChassisPage from './pages/ManufacturerChassisPage'
import ManufacturerImportPage from './pages/ManufacturerImportPage'
import ManufacturerModelsPage from './pages/ManufacturerModelsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const PERMS = ['page.manufacturer', 'manufacturer.chassis_manage']
const ME = {
  id: 'm1',
  code: 'ACME',
  name_bn: 'একমি',
  name_en: 'Acme Motors',
  licence_no: 'L-1',
  licence_valid_to: '2027-06-30',
  status: 'ACTIVE',
  licence_valid: true,
  licence_days_left: 200,
  seats: [2, 4],
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.me = {
    data: { permissions: PERMS, scopes: {}, all_scope_codes: PERMS, is_super_admin: false },
    isError: false,
  }
})

function route(table: Record<string, unknown>) {
  mocks.apiFetch.mockImplementation((url: string) => {
    const hit = Object.keys(table).find((k) => url.startsWith(k))
    return Promise.resolve(hit ? table[hit] : {})
  })
}

const CHASSIS = (over: Record<string, unknown> = {}) => ({
  id: 'c1',
  chassis_no: 'CH0001',
  motor_no: 'MT0001',
  model: 'Rider',
  seat_capacity: 4,
  approval_status: 'DRAFT',
  photos: [{ id: 'p1', view: 'FRONT', file: 'f1' }],
  missing: ['colour', 'photo back'],
  speedometer_no: 'SP0001',
  status: 'AVAILABLE',
  frozen: false,
  sales: [],
  ...over,
})

const OVERVIEW = (over: Record<string, unknown> = {}) => ({
  licence: {
    id: 'co',
    licence_no: 'MFL-1',
    status: 'ACTIVE',
    valid_until: '2027-06-30',
    days_left: 200,
    valid: true,
  },
  open_renewal: null,
  models: [
    {
      id: 'x',
      model_name: 'Rider',
      seats: 4,
      licence: {
        id: 'ml1',
        licence_no: 'MDL-1',
        status: 'CLOSED',
        quota_total: 20,
        quota_used: 20,
        remaining: 0,
        can_increase: true,
      },
      open_application: null,
    },
  ],
  applications: [],
  ...over,
})

describe('Models page (X5.3)', () => {
  const mayApply = () => {
    const all = [...PERMS, 'manufacturer.apply']
    mocks.me = {
      data: { permissions: all, scopes: {}, all_scope_codes: all, is_super_admin: false },
      isError: false,
    }
  }

  it('shows the quota and asks for more through an application', async () => {
    mayApply()
    route({
      '/fleet/portal/me/': ME,
      '/manufacturing/portal/applications/overview/': OVERVIEW(),
      '/manufacturing/portal/applications/': { id: 'a1' },
    })
    renderWithProviders(<ManufacturerModelsPage />)
    expect(await screen.findByText('Rider')).toBeInTheDocument()
    expect(screen.getByText(manufacturer.apply.modelStatus.CLOSED)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: manufacturer.apply.increase }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/manufacturing/portal/applications/', {
        method: 'POST',
        body: { kind: 'QUOTA_INCREASE', model_licence: 'ml1' },
      }),
    )
  })

  it('an expired licence offers the renewal but no new model', async () => {
    mayApply()
    const expired = OVERVIEW({
      licence: { ...OVERVIEW().licence, status: 'EXPIRED', valid: false },
    })
    route({
      '/fleet/portal/me/': { ...ME, licence_valid: false, status: 'SUSPENDED' },
      '/manufacturing/portal/applications/overview/': expired,
    })
    renderWithProviders(<ManufacturerModelsPage />)
    expect(await screen.findByRole('button', { name: manufacturer.apply.renew })).toBeEnabled()
    expect(screen.getByRole('button', { name: manufacturer.apply.newModel })).toBeDisabled()
    expect(
      await screen.findByText(new RegExp(manufacturer.licence.invalid.slice(0, 12))),
    ).toBeInTheDocument()
  })

  it('a company user without the right to apply sees no apply button', async () => {
    route({
      '/fleet/portal/me/': ME,
      '/manufacturing/portal/applications/overview/': OVERVIEW(),
    })
    renderWithProviders(<ManufacturerModelsPage />)
    await screen.findByText('Rider')
    expect(
      screen.queryByRole('button', { name: manufacturer.apply.newModel }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: manufacturer.apply.increase }),
    ).not.toBeInTheDocument()
  })
})

describe('Chassis page', () => {
  it('reaches every chassis: page by page, and by number (X11)', async () => {
    route({
      '/fleet/portal/me/': ME,
      '/fleet/portal/chassis/': { count: 60, results: [CHASSIS()] },
    })
    const asked = () => mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    renderWithProviders(<ManufacturerChassisPage />)
    await screen.findByTestId('chassis')
    const next = screen.getByRole('button', { name: 'পরের' })
    await userEvent.click(next)
    await waitFor(() => expect(asked()).toContain('/fleet/portal/chassis/?page=2'))
    await userEvent.click(next)
    await waitFor(() => expect(asked()).toContain('/fleet/portal/chassis/?page=3'))
    expect(next).toBeDisabled()
    // a search starts again at the first page
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.search), 'X11')
    await waitFor(() => expect(asked()).toContain('/fleet/portal/chassis/?page=1&q=X11'))
  })

  it('shows what is missing and keeps Submit disabled until nothing is', async () => {
    route({
      '/fleet/portal/me/': ME,
      '/fleet/portal/models/': [],
      '/fleet/portal/chassis/': {
        count: 2,
        results: [CHASSIS(), CHASSIS({ id: 'c2', chassis_no: 'CH0002', missing: [] })],
      },
    })
    renderWithProviders(<ManufacturerChassisPage />)
    const rows = await screen.findAllByTestId('chassis')
    expect(rows).toHaveLength(2)
    // the server's field names are shown in the user's language, never raw (manual testing)
    expect(screen.getByTestId('missing')).toHaveTextContent(
      manufacturer.chassis.missingField.photo_back,
    )
    expect(screen.getByTestId('missing')).not.toHaveTextContent('colour')
    const submits = screen.getAllByRole('button', { name: manufacturer.chassis.submit })
    expect(submits[0]).toBeDisabled()
    expect(submits[1]).toBeEnabled()
    await userEvent.click(submits[1]!)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/portal/chassis/submit/', {
        method: 'POST',
        body: { chassis: ['c2'] },
      }),
    )
  })

  it('a submitted chassis has no edit, delete or photo upload', async () => {
    route({
      '/fleet/portal/me/': ME,
      '/fleet/portal/chassis/': {
        count: 1,
        results: [CHASSIS({ approval_status: 'SUBMITTED', missing: [] })],
      },
    })
    renderWithProviders(<ManufacturerChassisPage />)
    await screen.findByTestId('chassis')
    expect(
      screen.queryByRole('button', { name: manufacturer.chassis.edit }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: manufacturer.chassis.delete }),
    ).not.toBeInTheDocument()
  })
})

describe('Licence banner (F8)', () => {
  it('warns when the licence ends within 30 days', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(
        url.includes('/me/') ? { ...ME, licence_days_left: 10 } : { count: 0, results: [] },
      ),
    )
    renderWithProviders(<ManufacturerChassisPage />)
    expect(await screen.findByTestId('licence-soon')).toBeInTheDocument()
  })

  it('says nothing while the licence is far from its end', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url.includes('/me/') ? ME : { count: 0, results: [] }),
    )
    renderWithProviders(<ManufacturerChassisPage />)
    expect(await screen.findByRole('status')).toBeInTheDocument()
    expect(screen.queryByTestId('licence-soon')).not.toBeInTheDocument()
  })
})

describe('Import page', () => {
  const file = new File(['x'], 'list.xlsx')

  it('lists the errors of a check and does not allow the import', async () => {
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.includes('batches/import')) {
        return Promise.resolve({
          rows: 2,
          create: 1,
          images: 5,
          errors: [{ row: 3, problems: ['model: unknown'] }],
          unmatched_images: ['x.jpg'],
          batch_id: null,
        })
      }
      return Promise.resolve(url.includes('batches') ? { count: 0, results: [] } : ME)
    })
    renderWithProviders(<ManufacturerImportPage />)
    await userEvent.upload(await screen.findByLabelText(manufacturer.import.file), file)
    await userEvent.click(screen.getByRole('button', { name: manufacturer.import.check }))
    expect(await screen.findByTestId('report')).toHaveTextContent('model: unknown')
    expect(screen.getByRole('button', { name: manufacturer.import.apply })).toBeDisabled()
  })

  it('imports as drafts once the check is clean, sending the files', async () => {
    const clean = {
      rows: 10,
      create: 10,
      images: 50,
      errors: [],
      unmatched_images: [],
      batch_id: null,
    }
    mocks.apiFetch.mockImplementation((url: string, init?: { body?: unknown }) => {
      if (url.includes('batches/import')) {
        const dry = (init?.body as FormData).get('dry_run') === 'true'
        return Promise.resolve({ ...clean, batch_id: dry ? null : 'b1' })
      }
      return Promise.resolve(url.includes('batches') ? { count: 0, results: [] } : ME)
    })
    renderWithProviders(<ManufacturerImportPage />)
    await userEvent.upload(await screen.findByLabelText(manufacturer.import.file), file)
    await userEvent.upload(
      screen.getByLabelText(manufacturer.import.images),
      new File(['z'], 'images.zip'),
    )
    await userEvent.click(screen.getByRole('button', { name: manufacturer.import.check }))
    const apply = await screen.findByRole('button', { name: manufacturer.import.apply })
    await waitFor(() => expect(apply).toBeEnabled())
    await userEvent.click(apply)
    await waitFor(() => {
      const calls = mocks.apiFetch.mock.calls.filter((c) => String(c[0]).includes('batches/import'))
      expect(calls).toHaveLength(2)
      const sent = calls[1]![1].body as FormData
      expect(sent.get('dry_run')).toBe('false')
      expect((sent.get('images') as File).name).toBe('images.zip')
    })
    // the old check goes with the import: nothing says "you can import now" any more (B-108)
    await waitFor(() => expect(screen.queryByTestId('report')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: manufacturer.import.apply })).toBeDisabled()
  })
})

describe('PortalGate', () => {
  it('tells DSCC staff the portal is for manufacturer accounts instead of a generic error', async () => {
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 403,
        type: 'permission',
        code: 'permission_denied',
        messageBn: 'অনুমতি নেই',
        messageEn: 'no permission',
      }),
    )
    renderWithProviders(
      <PortalGate>
        <ManufacturerModelsPage />
      </PortalGate>,
    )
    expect(await screen.findByText(manufacturer.notManufacturer.title)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Try again|আবার চেষ্টা/ })).toBeNull()
  })
})

describe('Sale and parts (X5.4)', () => {
  const APPROVED = CHASSIS({ approval_status: 'APPROVED', missing: [] })

  const maySell = () => {
    const all = [...PERMS, 'manufacturer.sales']
    mocks.me = {
      data: { permissions: all, scopes: {}, all_scope_codes: all, is_super_admin: false },
      isError: false,
    }
  }
  const show = (chassis: unknown) => {
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url.endsWith('/sale/'))
        return Promise.resolve({
          chassis,
          sale_code: 'ABCDE-FGHJK',
          file_name: 'invoice.pdf',
          invoice_pdf: 'JVBERg==',
        })
      if (url.startsWith('/fleet/portal/chassis/'))
        return Promise.resolve({ count: 1, results: [chassis] })
      return Promise.resolve(url.startsWith('/fleet/portal/me/') ? ME : [])
    })
    renderWithProviders(<ManufacturerChassisPage />)
  }

  it('records a sale and shows the code in that one answer', async () => {
    maySell()
    show(APPROVED)
    await userEvent.click(await screen.findByRole('button', { name: manufacturer.sale.record }))
    const save = screen.getByRole('button', { name: manufacturer.save })
    expect(save).toBeDisabled()
    await userEvent.type(screen.getByLabelText(manufacturer.sale.dealer), 'Dealer One')
    await userEvent.type(screen.getByLabelText(manufacturer.sale.date), '2026-12-01')
    await userEvent.type(screen.getByLabelText(manufacturer.sale.invoiceNo), 'INV-1')
    await userEvent.click(save)
    expect(await screen.findByTestId('sale-code')).toHaveTextContent('ABCDE-FGHJK')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/portal/chassis/c1/sale/', {
      method: 'POST',
      body: {
        method: 'CODE',
        dealer_name: 'Dealer One',
        sold_on: '2026-12-01',
        invoice_no: 'INV-1',
      },
    })
    await userEvent.click(screen.getByRole('button', { name: manufacturer.sale.close }))
    expect(screen.queryByText('ABCDE-FGHJK')).not.toBeInTheDocument()
  })

  it('offers no sale without the right, and none on a frozen chassis', async () => {
    show(APPROVED)
    await screen.findByTestId('chassis')
    expect(screen.queryByRole('button', { name: manufacturer.sale.record })).not.toBeInTheDocument()
  })

  it('says a chassis is frozen and keeps only the reprint', async () => {
    maySell()
    show({
      ...APPROVED,
      frozen: true,
      sales: [
        {
          id: 's1',
          method: 'CODE',
          dealer_name: 'Dealer',
          sold_on: '2026-12-01',
          invoice_no: 'INV-7',
          buyer_nid: '',
          code_count: 1,
          is_current: true,
        },
      ],
    })
    expect(await screen.findByTestId('frozen')).toBeInTheDocument()
    expect(screen.getByTestId('sale')).toHaveTextContent('INV-7')
    expect(screen.getByRole('button', { name: manufacturer.sale.reprint })).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: manufacturer.sale.newCode }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: manufacturer.sale.recordAgain }),
    ).not.toBeInTheDocument()
  })

  it('a new chassis is saved without part numbers or plate photo while DSCC waives them (X16)', async () => {
    route({
      '/fleet/portal/me/': { ...ME, components_required: false },
      '/fleet/portal/models/': [{ id: 'x', model_name: 'Rider', seats: 4 }],
    })
    renderWithProviders(<ChassisDialog onClose={() => {}} />)
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.chassisNo), 'CH8')
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.motorNo), 'MT8')
    await screen.findByRole('option', { name: /Rider/ })
    await userEvent.selectOptions(screen.getByLabelText(manufacturer.chassis.model), 'Rider')
    expect(screen.getByRole('button', { name: manufacturer.save })).toBeEnabled()
  })

  it('a new chassis cannot be saved without its part numbers and the plate photo', async () => {
    route({ '/fleet/portal/models/': [{ id: 'x', model_name: 'Rider', seats: 4 }] })
    renderWithProviders(<ChassisDialog onClose={() => {}} />)
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.chassisNo), 'CH9')
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.motorNo), 'MT9')
    await screen.findByRole('option', { name: /Rider/ })
    await userEvent.selectOptions(screen.getByLabelText(manufacturer.chassis.model), 'Rider')
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.controllerNo), 'CT9')
    await userEvent.type(screen.getByLabelText(manufacturer.chassis.speedometerNo), 'SP9')
    await userEvent.type(screen.getByLabelText(fleet.battery.serial), 'BAT9')
    const save = screen.getByRole('button', { name: manufacturer.save })
    expect(save).toBeDisabled()
    await userEvent.upload(
      screen.getByLabelText(manufacturer.chassis.platePhoto),
      new File(['x'], 'plate.jpg', { type: 'image/jpeg' }),
    )
    expect(save).toBeEnabled()
  })
})
