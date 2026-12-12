import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/tags.json'
import { renderWithProviders } from '@/test/utils'
import { ReadersTab } from './components/ReadersTab'
import WatchPage from './pages/WatchPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  navigate: vi.fn(),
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
vi.mock('react-router', async (orig) => ({
  ...(await orig<typeof import('react-router')>()),
  useNavigate: () => mocks.navigate,
}))
// the map needs a layout engine the test DOM does not have
vi.mock('@/shared/map/BaseMap', () => ({
  BaseMap: ({ children, label }: { children: React.ReactNode; label?: string }) => (
    <div role="region" aria-label={label}>
      {children}
    </div>
  ),
}))
vi.mock('react-leaflet', () => ({
  CircleMarker: ({ children }: { children: React.ReactNode }) => <i>{children}</i>,
  Tooltip: ({ children }: { children: React.ReactNode }) => <b>{children}</b>,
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
const EVENT = (over: Record<string, unknown> = {}) => ({
  id: 'w1',
  rule: 'MOVED_PLATE',
  status: 'NEW',
  registration_no: 'DHA-0001',
  plate_no_bn: 'ঢাকা মেট্রো ১',
  vehicle_id: 'v1',
  tag_uid: 'E2AA',
  uid: '',
  reader_code: 'van-1',
  reader_name: 'Traffic van',
  zone_code: 'Z1',
  latitude: 23.7,
  longitude: 90.4,
  first_seen_at: '2026-12-13T10:00:00+06:00',
  last_seen_at: '2026-12-13T10:05:00+06:00',
  read_count: 2,
  authentic: false,
  detail: {},
  acted_by_name: '',
  acted_at: null,
  note: '',
  ...over,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.navigate.mockReset()
  as(['page.watch', 'watch.manage'])
})

describe('the watch list', () => {
  beforeEach(() => {
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.includes('/open-case/'))
        return Promise.resolve({ subject_type: 'VEHICLE', subject_id: 'v1', place: 'x' })
      if (path.includes('/acknowledge/')) return Promise.resolve(EVENT({ status: 'ACKNOWLEDGED' }))
      if (path.includes('/dismiss/')) return Promise.resolve(EVENT({ status: 'DISMISSED' }))
      return Promise.resolve(page([EVENT()]))
    })
  })

  it('shows what was flagged, why, and that the read was not proven', async () => {
    renderWithProviders(<WatchPage />)
    expect(await screen.findByText('DHA-0001')).toBeInTheDocument()
    expect(screen.getAllByText(bn.watch.rules.MOVED_PLATE).length).toBeGreaterThan(0)
    expect(screen.getByText(bn.watch.unproven)).toBeInTheDocument()
  })

  it('acknowledges an event and files a case through the existing filing page', async () => {
    const user = userEvent.setup()
    renderWithProviders(<WatchPage />)
    await user.click(await screen.findByRole('button', { name: bn.watch.acknowledge }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/tags/watch/w1/acknowledge/',
        expect.objectContaining({ method: 'POST' }),
      ),
    )
    await user.click(await screen.findByRole('button', { name: bn.watch.fileCase }))
    await waitFor(() =>
      expect(mocks.navigate).toHaveBeenCalledWith('/enforcement/new?subject=VEHICLE&id=v1'),
    )
  })

  it('dismisses only with a reason', async () => {
    const user = userEvent.setup()
    renderWithProviders(<WatchPage />)
    await user.click(await screen.findByRole('button', { name: bn.watch.dismiss }))
    const form = within(screen.getByRole('form', { name: bn.watch.dismiss }))
    const submit = form.getByRole('button', { name: bn.watch.dismiss })
    expect(submit).toBeDisabled()
    await user.type(form.getByLabelText(bn.watch.dismissReason), 'a shop tag')
    expect(submit).toBeEnabled()
    await user.click(submit)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/tags/watch/w1/dismiss/',
        expect.objectContaining({ body: { note: 'a shop tag' } }),
      ),
    )
  })

  it('offers no action without the right to act', async () => {
    as(['page.watch'])
    renderWithProviders(<WatchPage />)
    expect(await screen.findByText('DHA-0001')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bn.watch.acknowledge })).toBeNull()
    expect(screen.queryByRole('button', { name: bn.watch.fileCase })).toBeNull()
  })
})

describe('the readers tab', () => {
  const READER = {
    id: 'r1',
    code: 'van-1',
    name: 'Traffic van',
    kind: 'HANDHELD',
    status: 'ACTIVE',
    last_seen_at: null,
  }
  beforeEach(() => {
    as(['tags.view', 'tags.manage_readers'])
    mocks.apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
      if (path.includes('/rotate/'))
        return Promise.resolve({ reader: READER, credential: 'ROTATED-CREDENTIAL-123' })
      if (init?.method === 'POST')
        return Promise.resolve({ reader: READER, credential: 'FIRST-CREDENTIAL-456' })
      return Promise.resolve(page([READER]))
    })
  })

  it('shows a new credential once and forgets it when it is closed', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ReadersTab />)
    await user.type(await screen.findByLabelText(bn.readers.code), 'van-1')
    await user.type(screen.getByLabelText(bn.readers.name), 'Traffic van')
    await user.click(screen.getByRole('button', { name: bn.readers.create }))
    expect(await screen.findByText('FIRST-CREDENTIAL-456')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: bn.readers.credentialDone }))
    expect(screen.queryByText('FIRST-CREDENTIAL-456')).toBeNull()
  })

  it('rotates a credential and shows the new one once', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ReadersTab />)
    await user.click(await screen.findByRole('button', { name: bn.readers.rotate }))
    expect(await screen.findByText('ROTATED-CREDENTIAL-123')).toBeInTheDocument()
  })

  it('needs a position for a fixed reader before it can be registered', async () => {
    const user = userEvent.setup()
    renderWithProviders(<ReadersTab />)
    await user.type(await screen.findByLabelText(bn.readers.code), 'gate-1')
    await user.type(screen.getByLabelText(bn.readers.name), 'Garage gate')
    await user.selectOptions(screen.getByLabelText(bn.readers.kind), 'FIXED')
    expect(screen.getByRole('button', { name: bn.readers.create })).toBeDisabled()
    await user.type(screen.getByLabelText(bn.readers.lat), '23.7')
    await user.type(screen.getByLabelText(bn.readers.lon), '90.4')
    expect(screen.getByRole('button', { name: bn.readers.create })).toBeEnabled()
  })
})
