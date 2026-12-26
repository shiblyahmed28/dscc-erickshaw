import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/tags.json'
import { renderWithProviders } from '@/test/utils'
import ManufacturerChipsPage from '@/features/manufacturer/pages/ManufacturerChipsPage'
import { RoadsideChipCheck } from './components/RoadsideChipCheck'
import TagsPage from './pages/TagsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  upload: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/files/upload', () => ({ uploadFile: mocks.upload }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

const page = (rows: unknown[]) => ({
  count: rows.length,
  next: null,
  previous: null,
  results: rows,
})
const NAME = { bn: 'একমি', en: 'Acme Motors' }
const ROW = (over: Record<string, unknown> = {}) => ({
  id: 'a1',
  allocation_no: 'CHA-2026-000001',
  manufacturer: 'm1',
  manufacturer_name: NAME,
  approved_model: 'md1',
  model_name: 'Rider',
  quantity: 2,
  numbers_by_dscc: true,
  status: 'PREPARED',
  note: '',
  handed_over_at: null,
  received_at: null,
  installed_count: 0,
  has_pdf: true,
  created_at: '2026-12-12T10:00:00+06:00',
  ...over,
})
const LINE = (over: Record<string, unknown> = {}) => ({
  id: 'l1',
  tag_id: 't1',
  uid: '04AABBCCDD0011',
  tag_status: 'PERSONALISED',
  chassis_no: 'ACMERIDER2026000001',
  installed_at: null,
  install_photo_id: null,
  replacement_open: false,
  ...over,
})
const DETAIL = (over: Record<string, unknown> = {}) => ({ ...ROW(over), lines: [LINE()] })

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.upload.mockReset()
  as(['tags.view', 'tags.allocate'])
})

describe('the allocations tab (DSCC)', () => {
  beforeEach(() => {
    mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
      if (path.startsWith('/tags/allocations/a1/hand-over/'))
        return Promise.resolve(DETAIL({ status: 'HANDED_OVER' }))
      if (path.startsWith('/tags/allocations/a1/')) return Promise.resolve(DETAIL())
      if (path.startsWith('/tags/allocations/') && init?.method === 'POST')
        return Promise.resolve(DETAIL())
      if (path.startsWith('/tags/allocations/')) return Promise.resolve(page([ROW()]))
      if (path.startsWith('/tags/replacements/'))
        return Promise.resolve(
          page([
            {
              id: 'r1',
              allocation_no: 'CHA-2026-000001',
              manufacturer_name: NAME,
              chassis_no: 'ACMERIDER2026000001',
              old_uid: '04AABBCCDD0011',
              new_uid: '',
              reason: 'cracked',
              status: 'REQUESTED',
              decided_at: null,
              decision_note: '',
              created_at: '2026-12-12T10:00:00+06:00',
            },
          ]),
        )
      if (path.startsWith('/fleet/manufacturers/'))
        return Promise.resolve([{ id: 'm1', name_bn: 'একমি', name_en: 'Acme Motors' }])
      if (path.startsWith('/fleet/models/'))
        return Promise.resolve([{ id: 'md1', manufacturer: 'm1', model_name: 'Rider' }])
      return Promise.resolve(page([]))
    })
  })

  it('lists allocations and hands one over from its detail', async () => {
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.allocations }))
    const table = await screen.findByRole('table', { name: bn.tabs.allocations })
    await user.click(within(table).getByText('CHA-2026-000001'))
    const lines = await screen.findByRole('table', { name: bn.allocations.lines })
    expect(within(lines).getByText('ACMERIDER2026000001')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: bn.allocations.handOver }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/allocations/a1/hand-over/', {
        method: 'POST',
      }),
    )
  })

  it('creates an allocation for a manufacturer and one of its models', async () => {
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.allocations }))
    await user.click(await screen.findByRole('button', { name: bn.allocations.add }))
    const form = await screen.findByRole('form', { name: bn.allocations.add })
    await user.selectOptions(within(form).getByLabelText(bn.allocations.maker), 'm1')
    await user.selectOptions(await within(form).findByLabelText(bn.allocations.model), 'md1')
    await user.type(within(form).getByLabelText(bn.allocations.quantity), '2')
    await user.click(within(form).getByRole('button', { name: bn.allocations.create }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/allocations/', {
        method: 'POST',
        body: { manufacturer: 'm1', approved_model: 'md1', quantity: 2, note: '' },
      }),
    )
  })

  it('says so when the companies cannot be read, not an empty list (B-111)', async () => {
    const answer = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) =>
      path.startsWith('/fleet/manufacturers/')
        ? Promise.reject(new Error('403'))
        : (answer(path, init) as Promise<unknown>),
    )
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.allocations }))
    await user.click(await screen.findByRole('button', { name: bn.allocations.add }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('form', { name: bn.allocations.add })).not.toBeInTheDocument()
  })

  it('decides a replacement request only with a reason', async () => {
    const user = userEvent.setup()
    renderWithProviders(<TagsPage />)
    await user.click(await screen.findByRole('tab', { name: bn.tabs.allocations }))
    const table = await screen.findByRole('table', { name: bn.replacements.title })
    await user.click(within(table).getByRole('button', { name: bn.replacements.approve }))
    const form = await screen.findByRole('form', { name: bn.replacements.approve })
    const submit = within(form).getByRole('button', { name: bn.replacements.approve })
    expect(submit).toBeDisabled()
    await user.type(within(form).getByLabelText(bn.replacements.note), 'seen')
    await user.click(submit)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/replacements/r1/decide/', {
        method: 'POST',
        body: { approve: true, note: 'seen' },
      }),
    )
  })

  it('hides the tab without the right to allocate', async () => {
    as(['tags.view'])
    renderWithProviders(<TagsPage />)
    await screen.findByRole('tab', { name: bn.tabs.batches })
    expect(screen.queryByRole('tab', { name: bn.tabs.allocations })).toBeNull()
  })
})

describe('the manufacturer chips page', () => {
  function portal(rows: unknown[], detail: unknown) {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.includes('/replacements/')) return Promise.resolve([])
      if (/\/tags\/portal\/allocations\/a1\//.test(path)) return Promise.resolve(detail)
      if (path.startsWith('/tags/portal/allocations/')) return Promise.resolve(page(rows))
      return Promise.resolve({})
    })
  }

  it('signs for a handed-over allocation', async () => {
    const user = userEvent.setup()
    as(['tags.install'])
    portal([ROW({ status: 'HANDED_OVER' })], DETAIL({ status: 'HANDED_OVER' }))
    renderWithProviders(<ManufacturerChipsPage />)
    await user.click(await screen.findByRole('button', { name: bn.portal.receive }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/portal/allocations/a1/receive/', {
        method: 'POST',
      }),
    )
  })

  it('says so when nothing was allocated yet', async () => {
    as(['tags.install'])
    portal([], {})
    renderWithProviders(<ManufacturerChipsPage />)
    expect(await screen.findByText(bn.portal.none)).toBeInTheDocument()
  })

  it('asks for another chip also before the chip is installed (B-114)', async () => {
    const user = userEvent.setup()
    as(['tags.install'])
    portal([ROW({ status: 'RECEIVED' })], DETAIL({ status: 'RECEIVED' }))
    renderWithProviders(<ManufacturerChipsPage />)
    await user.click(await screen.findByRole('button', { name: bn.portal.open }))
    await user.click(await screen.findByRole('button', { name: bn.portal.replace.ask }))
    expect(screen.getByRole('form', { name: bn.portal.replace.title })).toBeInTheDocument()
  })

  it('uploads the plate photo, then sends the first tap with it in the body', async () => {
    const user = userEvent.setup()
    as(['tags.install'])
    mocks.upload.mockResolvedValue({ id: 'f1' })
    portal([ROW({ status: 'RECEIVED' })], DETAIL({ status: 'RECEIVED' }))
    renderWithProviders(<ManufacturerChipsPage />)
    await user.click(await screen.findByRole('button', { name: bn.portal.open }))
    const form = await screen.findByRole('form', { name: bn.portal.install.title })
    await user.type(
      within(form).getByLabelText(bn.tap.url),
      'https://x.test/t/chassis?k=K1&p=AA&m=BB',
    )
    const file = new File(['x'], 'plate.jpg', { type: 'image/jpeg' })
    await user.upload(within(form).getByLabelText(bn.portal.install.photo), file)
    await user.click(within(form).getByRole('button', { name: bn.portal.install.run }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/tags/portal/allocations/install/', {
        method: 'POST',
        body: {
          url: 'https://x.test/t/chassis?k=K1&p=AA&m=BB',
          chassis_no: '',
          photo: 'f1',
        },
      }),
    )
  })

  it('asks for the chassis number only when DSCC did not give one', async () => {
    const user = userEvent.setup()
    as(['tags.install'])
    portal(
      [ROW({ status: 'RECEIVED', numbers_by_dscc: false })],
      DETAIL({ status: 'RECEIVED', numbers_by_dscc: false }),
    )
    renderWithProviders(<ManufacturerChipsPage />)
    await user.click(await screen.findByRole('button', { name: bn.portal.open }))
    const form = await screen.findByRole('form', { name: bn.portal.install.title })
    expect(within(form).getByLabelText(bn.portal.install.chassis)).toBeInTheDocument()
    expect(within(form).getByRole('button', { name: bn.portal.install.run })).toBeDisabled()
  })
})

describe('the roadside check', () => {
  const RESULT = {
    outcome: 'FAIL',
    ok: false,
    reason: 'UNKNOWN_TAG',
    flags: [],
    retry: false,
    recorded: false,
  }

  it('shows the reason to the officer and sends the address in the body', async () => {
    const user = userEvent.setup()
    as(['tags.verify'])
    mocks.apiFetch.mockResolvedValue(RESULT)
    renderWithProviders(<RoadsideChipCheck vehicleId="v1" />)
    await user.click(screen.getByRole('button', { name: bn.roadside.button }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(bn.tap.url), 'https://x.test/t/chassis?k=K1')
    await user.click(within(dialog).getByRole('button', { name: bn.tap.run }))
    expect(await within(dialog).findByText(bn.reason.UNKNOWN_TAG)).toBeInTheDocument()
    const call = mocks.apiFetch.mock.calls[0]
    expect(call?.[0]).toBe('/tags/vehicles/v1/chip-check/')
    expect(call?.[1]).toEqual({ method: 'POST', body: { url: 'https://x.test/t/chassis?k=K1' } })
  })

  it('asks to tap again when the tap proved nothing', async () => {
    const user = userEvent.setup()
    as(['tags.verify'])
    mocks.apiFetch.mockResolvedValue({ ...RESULT, reason: 'REPLAY', retry: true })
    renderWithProviders(<RoadsideChipCheck vehicleId="v1" />)
    await user.click(screen.getByRole('button', { name: bn.roadside.button }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(bn.tap.url), 'x')
    await user.click(within(dialog).getByRole('button', { name: bn.tap.run }))
    expect(await within(dialog).findByText(bn.tap.retry)).toBeInTheDocument()
  })

  it('is not offered without the right to check tags', () => {
    as(['page.vehicles'])
    renderWithProviders(<RoadsideChipCheck vehicleId="v1" />)
    expect(screen.queryByRole('button', { name: bn.roadside.button })).toBeNull()
  })
})
