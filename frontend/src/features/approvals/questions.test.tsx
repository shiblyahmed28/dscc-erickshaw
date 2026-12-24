import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/approvals.json'
import { renderWithProviders } from '@/test/utils'
import { QuestionsPanel } from './components/QuestionsPanel'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const as = (permissions: string[]) => {
  mocks.me = {
    data: { permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}
const asked = {
  id: 'q1',
  question: 'স্বাক্ষরটি কি সাম্প্রতিক?',
  asked_at: '2026-12-24T10:00:00+06:00',
  answer: '',
  answered_at: null as string | null,
  answer_files: [] as string[],
}
const serve = (clarifications: unknown[]) =>
  mocks.apiFetch.mockImplementation((_path: string, init?: { method?: string }) =>
    Promise.resolve(init?.method === 'POST' ? {} : { steps: [], clarifications }),
  )

beforeEach(() => mocks.apiFetch.mockReset())

describe('QuestionsPanel', () => {
  it('shows the officer the answer and the files sent with it', async () => {
    as(['approval.act'])
    serve([
      {
        ...asked,
        answer: 'হ্যাঁ, এই মাসের',
        answered_at: '2026-12-24T11:00:00+06:00',
        answer_files: ['f1', 'f2'],
      },
    ])
    renderWithProviders(<QuestionsPanel applicationId="a1" />)
    expect(await screen.findByText(/হ্যাঁ, এই মাসের/)).toBeInTheDocument()
    expect(screen.getAllByRole('button')).toHaveLength(2)
    expect(screen.queryByText(bn.questions.waiting)).not.toBeInTheDocument()
  })

  it('lets the counter record the answer of an applicant who came in person', async () => {
    as(['application.create_counter'])
    serve([asked])
    renderWithProviders(<QuestionsPanel applicationId="a1" />)
    await userEvent.type(await screen.findByLabelText(bn.questions.counterAnswer), ' yes ')
    await userEvent.click(screen.getByRole('button', { name: bn.questions.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/workflow/applications/a1/clarifications/q1/answer/',
        { method: 'POST', body: { answer: 'yes', file_ids: [] } },
      ),
    )
  })

  it('offers no answer box to an officer without the counter permission', async () => {
    as(['approval.act'])
    serve([asked])
    renderWithProviders(<QuestionsPanel applicationId="a1" />)
    expect(await screen.findByText(bn.questions.waiting)).toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  })
})
