import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import NotificationMatrixPage from './pages/NotificationMatrixPage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const MATRIX = {
  channels: ['EMAIL', 'SMS', 'IN_APP', 'PUSH'],
  events: [
    {
      code: 'application.approved',
      module: 'application',
      name_bn: 'আবেদন অনুমোদিত',
      name_en: 'Application approved',
      has_context: true,
    },
    {
      code: 'scan.recorded',
      module: 'scan',
      name_bn: 'স্ক্যান নথিভুক্ত',
      name_en: 'Scan recorded',
      has_context: false,
    },
  ],
  columns: [
    { audience: 'APPLICANT', label: { bn: 'আবেদনকারী', en: 'Applicant' } },
    { audience: 'OWNER', label: { bn: 'মালিক', en: 'Owner' } },
  ],
  cells: { 'application.approved|APPLICANT': { channels: ['IN_APP'], rule_id: 'r1' } },
  templates: ['application.approved|IN_APP'],
  add_options: {
    roles: [{ code: 'cro', name_bn: 'সিআরও', name_en: 'CRO' }],
    organisations: [{ code: 'POLICE', name_bn: 'পুলিশ', name_en: 'Police' }],
  },
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('notification matrix (W2.2)', () => {
  it('shows events as rows, recipients as columns, and the channels that are on', async () => {
    mocks.apiFetch.mockResolvedValue(MATRIX)
    renderWithProviders(<NotificationMatrixPage />)
    expect(await screen.findByText('আবেদন অনুমোদিত')).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'আবেদনকারী' })).toBeInTheDocument()
    const on = screen.getByRole('button', { name: /আবেদন অনুমোদিত · আবেদনকারী · অ্যাপের ভেতরে/ })
    expect(on).toHaveAttribute('aria-pressed', 'true')
    const off = screen.getByRole('button', { name: /আবেদন অনুমোদিত · আবেদনকারী · এসএমএস/ })
    expect(off).toHaveAttribute('aria-pressed', 'false')
    // an internal event has no toggles
    const row = screen.getByText('স্ক্যান নথিভুক্ত').closest('tr') as HTMLElement
    expect(within(row).queryAllByRole('button')).toHaveLength(0)
  })

  it('switching SMS on saves that cell with the other channels kept', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue(MATRIX)
    renderWithProviders(<NotificationMatrixPage />)
    await user.click(
      await screen.findByRole('button', { name: /আবেদন অনুমোদিত · আবেদনকারী · এসএমএস/ }),
    )
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/notify/matrix/cell/', {
        method: 'PUT',
        body: {
          event_code: 'application.approved',
          audience: 'APPLICANT',
          channels: ['IN_APP', 'SMS'],
        },
      }),
    )
  })

  it('switching the only channel off sends an empty list', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue(MATRIX)
    renderWithProviders(<NotificationMatrixPage />)
    await user.click(
      await screen.findByRole('button', { name: /আবেদন অনুমোদিত · আবেদনকারী · অ্যাপের ভেতরে/ }),
    )
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/notify/matrix/cell/',
        expect.objectContaining({ body: expect.objectContaining({ channels: [] }) }),
      ),
    )
  })

  it('adds a role column to choose recipients beyond the fixed ones', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue(MATRIX)
    renderWithProviders(<NotificationMatrixPage />)
    await screen.findByText('আবেদন অনুমোদিত')
    await user.selectOptions(screen.getByLabelText('প্রাপকের কলাম যোগ করুন'), 'ROLE:cro')
    await user.click(screen.getByRole('button', { name: 'যোগ করুন' }))
    expect(screen.getByRole('columnheader', { name: 'সিআরও' })).toBeInTheDocument()
  })
})
