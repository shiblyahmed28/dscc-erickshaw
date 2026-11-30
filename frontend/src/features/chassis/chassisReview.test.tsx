import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import manufacturer from '@/locales/bn/manufacturer.json'
import { renderWithProviders } from '@/test/utils'
import ChassisReviewPage from './pages/ChassisReviewPage'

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

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

const row = (n: number) => ({
  id: `c${n}`,
  chassis_no: `CH000${n}`,
  motor_no: `MT000${n}`,
  model: 'Rider',
  seat_capacity: 4,
  manufacturer_name_bn: 'একমি',
  manufacturer_name_en: 'Acme',
  photos: [{ id: 'p', view: 'FRONT', file: 'f' }],
  review_note: '',
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (init?.method === 'POST') return Promise.resolve({ count: 2 })
    if (url.includes('/batches/')) {
      return Promise.resolve({
        results: [
          {
            id: 'b1',
            batch_no: 'CB-2026-000001',
            submitted_at: null,
            manufacturer_code: 'ACME',
            manufacturer_name_bn: 'একমি',
            manufacturer_name_en: 'Acme',
            waiting: 2,
          },
        ],
      })
    }
    return Promise.resolve({ results: [row(1), row(2)] })
  })
})

describe('Chassis review page', () => {
  it('a verification officer verifies the selected rows, and a return needs a reason', async () => {
    as(['page.chassis_review', 'chassis.verify'])
    renderWithProviders(<ChassisReviewPage />)
    expect(await screen.findAllByTestId('review-row')).toHaveLength(2)
    const verify = screen.getByRole('button', { name: manufacturer.review.verify })
    const back = screen.getByRole('button', { name: manufacturer.review.return })
    expect(verify).toBeDisabled() // nothing picked yet
    await userEvent.click(screen.getByLabelText('CH0001'))
    expect(verify).toBeEnabled()
    expect(back).toBeDisabled() // no reason yet
    await userEvent.type(
      screen.getByLabelText(new RegExp(manufacturer.review.note.slice(0, 5))),
      'blurry',
    )
    expect(back).toBeEnabled()
    await userEvent.click(back)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/chassis-review/verify/', {
        method: 'POST',
        body: { decision: 'RETURNED', chassis: ['c1'], note: 'blurry' },
      }),
    )
  })

  it('shows each picture of a chassis as a thumbnail', async () => {
    as(['page.chassis_review', 'chassis.verify'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve({ count: 1 })
      if (url.includes('/core/files/')) {
        return Promise.resolve({ url: 'https://files.test/p.jpg', expires_at: '' })
      }
      if (url.includes('/batches/')) return Promise.resolve({ results: [] })
      return Promise.resolve({
        results: [{ ...row(1), photos: [{ id: 'p1', view: 'FRONT', file: 'f1' }] }],
      })
    })
    renderWithProviders(<ChassisReviewPage />)
    const img = await screen.findByRole('img')
    expect(img).toHaveAttribute('src', 'https://files.test/p.jpg')
  })

  it('the CRO sees only the approval step and approves everything with select all', async () => {
    as(['page.chassis_review', 'chassis.approve'])
    renderWithProviders(<ChassisReviewPage />)
    expect(await screen.findAllByTestId('review-row')).toHaveLength(2)
    expect(screen.queryByRole('tab')).not.toBeInTheDocument() // one step only
    expect(
      screen.queryByRole('button', { name: manufacturer.review.verify }),
    ).not.toBeInTheDocument()
    await userEvent.click(
      screen.getByLabelText(new RegExp(manufacturer.review.selectAll.slice(0, 6))),
    )
    await userEvent.click(screen.getByRole('button', { name: manufacturer.review.approve }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/fleet/chassis-review/decide/', {
        method: 'POST',
        body: { approve: true, chassis: ['c1', 'c2'], note: '' },
      }),
    )
  })

  it('someone with both permissions gets two steps, someone with neither gets a message', async () => {
    as(['page.chassis_review', 'chassis.verify', 'chassis.approve'])
    const first = renderWithProviders(<ChassisReviewPage />)
    expect(await screen.findAllByRole('tab')).toHaveLength(2)
    first.unmount()
    as(['page.chassis_review'])
    renderWithProviders(<ChassisReviewPage />)
    expect(await screen.findByText(manufacturer.review.noAccess)).toBeInTheDocument()
  })
})

describe('model review (X1.1)', () => {
  it('a model.review holder approves a pending model; reject needs a reason', async () => {
    as(['page.chassis_review', 'model.review'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve({ id: 'm1', status: 'APPROVED' })
      if (url === '/fleet/model-review/')
        return Promise.resolve({
          results: [
            {
              id: 'm1',
              model_name: 'Zip',
              seats: 4,
              status: 'PENDING',
              manufacturer_code: 'ACME',
              manufacturer_name_bn: 'একমি',
              manufacturer_name_en: 'Acme',
              created_at: '2026-12-01T00:00:00Z',
            },
          ],
        })
      return Promise.resolve({ results: [] })
    })
    renderWithProviders(<ChassisReviewPage />)
    expect(await screen.findByText(/Zip · একমি/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: manufacturer.review.modelReject })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: manufacturer.review.modelApprove }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/fleet/model-review/m1/decide/',
        expect.objectContaining({ method: 'POST', body: { approve: true, note: '' } }),
      ),
    )
  })
})
