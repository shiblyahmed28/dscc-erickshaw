import bnDriving from '@/locales/bn/driving.json'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import drv from '@/locales/bn/driving.json'
import { renderWithProviders } from '@/test/utils'
import DrivingExamPage from '@/features/driving/pages/DrivingExamPage'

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

const SUMMARY = {
  application_id: 'd1',
  state: 'ISSUED',
  permit_valid: true,
  attempts_made: 0,
  max_attempts: 3,
  attempts_left: 3,
  retake_wait_days: 7,
  retake_available_on: '',
  can_attempt: true,
  pass_percent: 60,
  missed_counts_as_attempt: true,
  appointment: {},
  attempts: [],
  last_outcome: '',
}

const LIST = {
  rows: [
    {
      id: 'd1',
      application_no: 'DLA-2026-000001',
      state: 'ISSUED',
      applicant_name: 'মাহমুদা আক্তার',
    },
  ],
}

const SLOT = {
  id: 's1',
  place_name_bn: 'ধানমন্ডি পরীক্ষা কেন্দ্র',
  place_name_en: 'Dhanmondi exam centre',
  date: '2026-12-10',
  start_time: '10:00:00',
  end_time: '11:00:00',
  booked: 0,
  capacity: 5,
}

const RUN = {
  id: 'r1',
  kind: 'DL_EXAM',
  status: 'SIGNED',
  result: 'PASS',
  application: 'd1',
}

beforeEach(() => {
  mocks.me = {
    data: {
      id: 'u',
      permissions: [
        'page.checklists',
        'checklist.fill',
        'appointment.schedule',
        'page.applications',
      ],
      scopes: {},
      all_scope_codes: [],
      is_super_admin: false,
    },
    isError: false,
  }
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path === '/driving/exam/applications/') return Promise.resolve(LIST)
    if (path.startsWith('/driving/exam/applications/')) return Promise.resolve(SUMMARY)
    if (path.includes('appointment-slots')) return Promise.resolve({ results: [SLOT], count: 1 })
    if (path.includes('checklist-runs')) return Promise.resolve({ results: [RUN], count: 1 })
    if (path.includes('application-options') || path.includes('options'))
      return Promise.resolve({ open: true, checklist_kinds: ['DL_EXAM'] })
    return Promise.resolve([])
  })
})

describe('the driving exam (X6.2)', () => {
  it('shows an attempt outcome in words, not as its code (XR-2)', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/driving/exam/applications/') return Promise.resolve(LIST)
      if (path.startsWith('/driving/exam/applications/'))
        return Promise.resolve({
          ...SUMMARY,
          state: 'EXAM_FAILED',
          attempts_made: 1,
          attempts: [
            { id: 'a1', attempt_no: 1, outcome: 'FAIL', exam_date: '2026-12-01', details: {} },
          ],
          last_outcome: 'FAIL',
        })
      return Promise.resolve([])
    })
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    await user.click(await screen.findByRole('button', { name: drv.exam.open }))
    expect(await screen.findByText(drv.exam.outcome.FAIL)).toBeInTheDocument()
    expect(screen.queryByText('FAIL')).not.toBeInTheDocument()
  })

  it('lists the driving applications waiting for an exam', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    expect(await screen.findByText(/DLA-2026-000001/)).toBeInTheDocument()
    expect(screen.getByText(/মাহমুদা আক্তার/)).toBeInTheDocument()
  })

  it('shows the rules in force when the exam is opened', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    await user.click(await screen.findByRole('button', { name: drv.exam.open }))
    // the pass mark, the attempts and the retake wait come from the settings
    expect(await screen.findByText(drv.exam.passPercent)).toBeInTheDocument()
    expect(screen.getByText(drv.exam.attempts)).toBeInTheDocument()
    // manual testing: counts follow the language, so Bangla digits on a Bangla page
    expect(screen.getByText('০ / ৩')).toBeInTheDocument()
    expect(screen.getByText(drv.exam.waitDays)).toBeInTheDocument()
  })

  it('books the exam at the chosen slot', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    await user.click(await screen.findByRole('button', { name: drv.exam.open }))
    await user.click(await screen.findByRole('button', { name: drv.exam.book }))
    // which centre, and Bangla digits: two slots at one time must differ on the screen (X11, I-44)
    expect(
      await screen.findByRole('option', {
        name: '১০ ডিসেম্বর ২০২৬ ১০:০০ · ধানমন্ডি পরীক্ষা কেন্দ্র · ০/৫',
      }),
    ).toBeInTheDocument()
    await user.selectOptions(await screen.findByLabelText(drv.exam.slot), 's1')
    await user.click(screen.getByRole('button', { name: drv.exam.confirmBooking }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/driving/exam/applications/d1/book/', {
        method: 'POST',
        body: { slot: 's1' },
      }),
    )
  })

  // manual testing: an absent applicant has no score sheet, so the button never appeared
  it('offers to record an absence for a booked exam without a score sheet', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/driving/exam/applications/') return Promise.resolve(LIST)
      if (path.startsWith('/driving/exam/applications/'))
        return Promise.resolve({
          ...SUMMARY,
          appointment: { id: 'ap1', date: '2026-12-10', start_time: '10:00:00' },
        })
      return Promise.resolve([])
    })
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    await user.click(await screen.findByRole('button', { name: drv.exam.open }))
    expect(await screen.findByRole('button', { name: drv.exam.recordAbsence })).toBeInTheDocument()
  })

  it('records the attempt from the signed score sheet', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Routes>
        <Route path="/driving/exam" element={<DrivingExamPage />} />
      </Routes>,
      { route: '/driving/exam' },
    )
    await user.click(await screen.findByRole('button', { name: drv.exam.open }))
    await user.click(await screen.findByRole('button', { name: drv.exam.recordAttempt }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/driving/exam/applications/d1/attempt/', {
        method: 'POST',
        body: { run: 'r1' },
      }),
    )
  })
})

describe('the exam screen offers only what the server will accept', () => {
  const show = async (summary: object) => {
    const user = userEvent.setup()
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path === '/driving/exam/applications/') return Promise.resolve(LIST)
      if (path.startsWith('/driving/exam/applications/')) return Promise.resolve(summary)
      if (path.includes('checklist-runs')) return Promise.resolve({ results: [RUN], count: 1 })
      if (path.includes('options'))
        return Promise.resolve({ open: true, checklist_kinds: ['DL_EXAM'] })
      return Promise.resolve([])
    })
    renderWithProviders(<DrivingExamPage />)
    await user.click(await screen.findByRole('button', { name: bnDriving.exam.open }))
    await screen.findByText(bnDriving.exam.passPercent)
  }
  const attempt = (outcome: string) => ({
    id: 'x1',
    run_id: 'r1',
    attempt_no: 1,
    outcome,
    exam_date: '2026-12-01',
    signed_at: '',
    details: {},
  })

  it('has no booking or recording once the exam is passed', async () => {
    await show({
      ...SUMMARY,
      can_attempt: false,
      last_outcome: 'PASS',
      attempts: [attempt('PASS')],
    })
    expect(screen.queryByRole('button', { name: bnDriving.exam.book })).toBeNull()
    expect(screen.queryByRole('button', { name: bnDriving.exam.recordAttempt })).toBeNull()
  })

  it('a signed sheet must be recorded before anything else (B-153)', async () => {
    await show({
      ...SUMMARY,
      sheet_waiting: true,
      appointment: { ...SUMMARY.appointment, id: 'ap1' },
      attempts: [],
    })
    await screen.findByRole('button', { name: bnDriving.exam.recordAttempt })
    expect(screen.getByText(bnDriving.exam.sheetWaiting)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bnDriving.exam.cancelBooking })).toBeNull()
    expect(screen.queryByRole('button', { name: bnDriving.exam.recordAbsence })).toBeNull()
  })

  it('does not offer to record a score sheet twice', async () => {
    await show({ ...SUMMARY, last_outcome: 'FAIL', attempts: [attempt('FAIL')] })
    await screen.findByRole('button', { name: bnDriving.exam.book })
    expect(screen.queryByRole('button', { name: bnDriving.exam.recordAttempt })).toBeNull()
  })
})
