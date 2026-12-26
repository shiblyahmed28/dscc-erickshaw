import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import loc from '@/locales/bn/appointments.json'
import common from '@/locales/bn/common.json'
import { checkFile } from '@/shared/files/validation'
import { renderWithProviders } from '@/test/utils'
import ChecklistRunPage from '@/features/checklists/pages/ChecklistRunPage'
import { AppointmentPanel } from './components/AppointmentPanel'
import { OfficerPicker } from './components/OfficerPicker'
import AppointmentsPage from './pages/AppointmentsPage'
import PlacesPage from './pages/PlacesPage'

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

const APPT = {
  id: 'ap1',
  application: {
    id: 'a1',
    application_no: 'GLA-2026-000001',
    type: 'GARAGE_LICENCE',
    state: 'UNDER_VERIFICATION',
    applicant_bn: 'শিরিন আক্তার',
    applicant_en: 'SHIRIN AKTER',
  },
  purpose: 'SITE_VISIT',
  status: 'SCHEDULED',
  slot: null,
  place: null,
  place_name_bn: '',
  place_name_en: '',
  location: 'ধানমন্ডি ২৭',
  date: '2030-01-05',
  start_time: '10:00:00',
  end_time: null,
  officers: [{ id: 'o1', name: 'কর্মকর্তা' }],
  note: '',
  reason: '',
  reschedule_count: 0,
  history: [],
}

const RUN = {
  id: 'r1',
  kind: 'DL_EXAM',
  version: 1,
  application: 'a1',
  application_no: 'DLA-2026-000001',
  appointment: null,
  status: 'DRAFT',
  filled_by_name: 'কর্মকর্তা',
  total_points: null,
  max_points: null,
  percent: null,
  result: '',
  signed_at: null,
  template: {
    id: 't1',
    kind: 'DL_EXAM',
    version: 1,
    name_bn: 'পরীক্ষা',
    name_en: 'Exam',
    sections: [
      {
        code: 'oral',
        name_bn: 'মৌখিক',
        name_en: 'Oral',
        items: [
          {
            code: 'marks',
            name_bn: 'প্রাপ্ত নম্বর',
            name_en: 'Marks',
            item_type: 'SCORE',
            weight: '1.00',
            max_score: '100.00',
            is_mandatory: true,
            photo_required: false,
          },
        ],
      },
    ],
  },
  answers: {},
  limits: {},
  missing: ['oral.marks'],
  summary: {},
}

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/licensing/appointments/?')) return Promise.resolve({ results: [APPT] })
    if (path.startsWith('/licensing/applications/'))
      return Promise.resolve({ purposes: ['SITE_VISIT'], checklist_kinds: [], open: true })
    if (path.startsWith('/licensing/appointment-slots/')) return Promise.resolve({ results: [] })
    if (path === '/licensing/appointment-officers/')
      return Promise.resolve([
        { id: 'o1', name: 'কর্মকর্তা', role_bn: 'গ্যারেজ পরিদর্শক', role_en: 'Garage inspector' },
      ])
    if (path.startsWith('/licensing/checklist-runs/')) return Promise.resolve(RUN)
    return Promise.resolve(APPT)
  })
})

describe('appointments (X3.3)', () => {
  it('lists my appointments with a link to the application', async () => {
    as(['page.appointments', 'page.applications'])
    renderWithProviders(<AppointmentsPage />)
    expect(await screen.findByRole('link', { name: /GLA-2026-000001/ })).toHaveAttribute(
      'href',
      '/licence-applications/a1',
    )
    // read only without appointment.schedule
    expect(screen.queryByRole('button', { name: loc.move })).toBeNull()
    expect(mocks.apiFetch.mock.calls.some(([p]) => String(p).includes('mine=1'))).toBe(true)
  })

  // X3.4: a committee member is assigned to visits and cannot open the officer review page
  it('names the application without a link for who cannot open it', async () => {
    as(['page.appointments'])
    renderWithProviders(<AppointmentsPage />)
    expect(await screen.findByText(/GLA-2026-000001/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /GLA-2026-000001/ })).toBeNull()
  })

  it('opens the checklists of an assigned application from my appointments', async () => {
    as(['page.appointments', 'page.checklists', 'checklist.fill'])
    const user = userEvent.setup()
    renderWithProviders(<AppointmentsPage />)
    await user.click(await screen.findByRole('button', { name: loc.checklist.panel }))
    expect(await screen.findByRole('heading', { name: loc.checklist.panel })).toBeInTheDocument()
  })

  it('moves the officers and records the reason without changing the time', async () => {
    as(['page.appointments', 'appointment.schedule'])
    const user = userEvent.setup()
    renderWithProviders(<AppointmentsPage />)
    await user.click(await screen.findByRole('button', { name: loc.move }))
    await user.type(screen.getByLabelText(loc.field.reason), 'officer ill')
    await user.click(screen.getByRole('button', { name: loc.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointments/ap1/reschedule/', {
        method: 'POST',
        body: { officers: ['o1'], reason: 'officer ill' },
      }),
    )
  })

  it('leaves out an officer who can no longer be assigned, and says so', async () => {
    as(['page.appointments', 'appointment.schedule'])
    const left = {
      ...APPT,
      officers: [...APPT.officers, { id: 'o2', name: 'বদলি হওয়া' }],
      status: 'SCHEDULED',
    }
    const base = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation((path: string) =>
      path.startsWith('/licensing/appointments/?')
        ? Promise.resolve({ results: [left] })
        : base(path),
    )
    const user = userEvent.setup()
    renderWithProviders(<AppointmentsPage />)
    await user.click(await screen.findByRole('button', { name: loc.move }))
    expect(
      await screen.findByText(loc.officersGone.replace('{{names}}', 'বদলি হওয়া')),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: loc.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointments/ap1/reschedule/', {
        method: 'POST',
        body: { officers: ['o1'], reason: '' },
      }),
    )
  })

  it('says in the reader’s language why the system cancelled', async () => {
    as(['page.appointments'])
    mocks.apiFetch.mockImplementation(() =>
      Promise.resolve({
        results: [{ ...APPT, status: 'CANCELLED', reason: 'APPLICATION_WITHDRAWN' }],
      }),
    )
    renderWithProviders(<AppointmentsPage />)
    expect(
      await screen.findByText(new RegExp(loc.systemReason.APPLICATION_WITHDRAWN)),
    ).toBeInTheDocument()
  })

  it('edits a place and opens a closed slot again', async () => {
    as(['page.appointments', 'appointment.manage_places'])
    const place = {
      id: 'p1',
      name_bn: 'কেন্দ্র',
      name_en: 'Centre',
      address_bn: '',
      address_en: '',
      ward: null,
      purposes: ['SITE_VISIT'],
      is_active: true,
    }
    const slot = {
      id: 's1',
      place: 'p1',
      date: '2030-01-05',
      start_time: '10:00:00',
      end_time: '11:00:00',
      capacity: 1,
      booked: 0,
      is_open: false,
    }
    mocks.apiFetch.mockImplementation((path: string) => {
      if (path.startsWith('/licensing/appointment-places/?'))
        return Promise.resolve({ results: [place] })
      if (path.startsWith('/licensing/appointment-slots/?'))
        return Promise.resolve({ results: [slot] })
      if (path === '/geo/lookup/wards/')
        return Promise.resolve([{ id: 'w1', number: 7, name_bn: 'ওয়ার্ড ৭', name_en: 'Ward 7' }])
      return Promise.resolve({})
    })
    const user = userEvent.setup()
    renderWithProviders(<PlacesPage />)
    await user.click(await screen.findByRole('button', { name: loc.places.edit }))
    const form = within(screen.getByRole('form', { name: loc.places.edit }))
    await user.type(form.getByLabelText(loc.places.addressEn), '27 Road')
    await user.selectOptions(form.getByLabelText(loc.places.ward), 'w1')
    await user.click(form.getByRole('button', { name: loc.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointment-places/p1/', {
        method: 'PATCH',
        body: {
          name_bn: 'কেন্দ্র',
          name_en: 'Centre',
          address_bn: '',
          address_en: '27 Road',
          ward: 'w1',
          purposes: ['SITE_VISIT'],
        },
      }),
    )
    await user.click(screen.getByRole('button', { name: loc.places.slots }))
    await user.click(await screen.findByRole('button', { name: loc.places.reopen }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointment-slots/s1/reopen/', {
        method: 'POST',
      }),
    )
  })

  it('sets a visit on a date of the officer, with officers', async () => {
    as(['page.appointments', 'appointment.schedule'])
    const user = userEvent.setup()
    renderWithProviders(<AppointmentPanel applicationId="a1" />)
    await user.click(await screen.findByRole('button', { name: loc.schedule }))
    await user.click(screen.getByRole('radio', { name: loc.useDate }))
    await user.type(screen.getByLabelText(loc.field.date), '2030-02-01')
    await user.click(await screen.findByRole('checkbox', { name: 'কর্মকর্তা গ্যারেজ পরিদর্শক' }))
    await user.click(screen.getByRole('button', { name: loc.schedule }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointments/', {
        method: 'POST',
        body: {
          application: 'a1',
          purpose: 'SITE_VISIT',
          officers: ['o1'],
          date: '2030-02-01',
          start_time: null,
          location: '',
        },
      }),
    )
  })

  it('cancels only with a reason', async () => {
    as(['page.appointments', 'appointment.schedule'])
    const user = userEvent.setup()
    renderWithProviders(<AppointmentsPage />)
    await user.click(await screen.findByRole('button', { name: loc.cancel }))
    expect(screen.getByRole('button', { name: common.action.confirm })).toBeDisabled()
    await user.type(screen.getByLabelText(common.confirm.reasonLabel), 'holiday')
    await user.click(screen.getByRole('button', { name: common.action.confirm }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/appointments/ap1/cancel/', {
        method: 'POST',
        body: { reason: 'holiday' },
      }),
    )
  })
})

describe('checklists (X3.3)', () => {
  const page = () =>
    renderWithProviders(
      <Routes>
        <Route path="/checklists/runs/:id" element={<ChecklistRunPage />} />
      </Routes>,
      { route: '/checklists/runs/r1' },
    )

  it('saves the marks typed and then asks before signing', async () => {
    as(['page.checklists', 'checklist.fill'])
    const user = userEvent.setup()
    page()
    await user.type(await screen.findByRole('spinbutton'), '75')
    await user.click(screen.getByRole('button', { name: loc.checklist.sign }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/licensing/checklist-runs/r1/answers/', {
        method: 'PUT',
        body: {
          answers: [
            { item: 'oral.marks', yes: null, number: '75', text: '', remarks: '', photo: null },
          ],
        },
      }),
    )
    expect(await screen.findByText(loc.checklist.signHelp)).toBeInTheDocument()
  })

  it('does not call an item optional when its photo blocks signing (B-053)', async () => {
    as(['page.checklists', 'checklist.fill'])
    const served = mocks.apiFetch.getMockImplementation()!
    mocks.apiFetch.mockImplementation(async (...args: unknown[]) => {
      const out = structuredClone(await served(...args)) as {
        template?: { sections: { items: { is_mandatory: boolean; photo_required: boolean }[] }[] }
      }
      for (const item of out?.template?.sections[0]?.items ?? []) {
        item.is_mandatory = false
        item.photo_required = true
      }
      return out
    })
    page()
    expect(
      await screen.findByText(`(${loc.checklist.photoRequired})`, { exact: false }),
    ).toBeInTheDocument()
    expect(screen.queryByText(new RegExp(loc.checklist.optional))).toBeNull()
  })

  it('is read only without checklist.fill', async () => {
    as(['page.checklists'])
    page()
    expect(await screen.findByRole('spinbutton')).toBeDisabled()
    expect(screen.queryByRole('button', { name: loc.checklist.sign })).toBeNull()
  })

  it('takes only pictures as checklist photos', () => {
    const file = (name: string, type: string) => ({ name, type, size: 10 })
    expect(checkFile(file('a.jpg', 'image/jpeg'), 'CHECKLIST_PHOTO')).toBeNull()
    expect(checkFile(file('a.pdf', 'application/pdf'), 'CHECKLIST_PHOTO')).toBe('type')
  })
})

describe('OfficerPicker', () => {
  it('a long list is searched by name or role, and the chosen ones stay in sight', async () => {
    const options = Array.from({ length: 12 }, (_, i) => ({
      id: `o${i}`,
      name: `কর্মকর্তা ${i}`,
      role_bn: i === 7 ? 'গ্যারেজ পরিদর্শক' : 'নিরীক্ষক',
      role_en: '',
    }))
    const user = userEvent.setup()
    renderWithProviders(<OfficerPicker options={options} value={['o1']} onChange={() => {}} />)
    expect(screen.getAllByRole('checkbox')).toHaveLength(12)
    await user.type(screen.getByRole('searchbox', { name: loc.findOfficer }), 'গ্যারেজ')
    expect(screen.getAllByRole('checkbox')).toHaveLength(2)
    expect(screen.getByLabelText(/কর্মকর্তা 1/)).toBeChecked()
  })
})
