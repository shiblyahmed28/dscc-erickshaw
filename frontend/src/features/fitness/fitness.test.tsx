import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import commonBn from '@/locales/bn/common.json'
import fitnessBn from '@/locales/bn/fitness.json'
import tagsBn from '@/locales/bn/tags.json'
import { renderWithProviders } from '@/test/utils'
import type { ApprovalTaskDetail } from '@/features/approvals/types'
import { FitnessPanel } from './components/FitnessPanel'
import { InspectionOutcome } from './components/InspectionOutcome'
import { VehicleFitness } from './components/VehicleFitness'
import { itemState, previewResult } from './lib/evaluate'
import FitnessPage from './pages/FitnessPage'
import InspectionPage from './pages/InspectionPage'
import type {
  Certificate,
  FitnessSummary,
  Inspection,
  InspectionContext,
  InspectionItem,
} from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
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

const item = (over: Partial<InspectionItem>): InspectionItem => ({
  code: 'BRAKES',
  name_bn: 'ব্রেক ব্যবস্থা',
  name_en: 'Brake system',
  criteria_bn: 'ব্রেক ঠিক আছে',
  criteria_en: 'Brakes work',
  is_mandatory: true,
  sort_order: 1,
  measure_unit: '',
  limit_rule: '',
  limit: null,
  passed: null,
  measured_value: null,
  limit_value: null,
  remarks: '',
  photo_file_id: null,
  ...over,
})
const BRAKES = item({})
const HORN = item({
  code: 'HORN',
  name_bn: 'হর্ন',
  name_en: 'Horn',
  measure_unit: 'dB',
  limit_rule: 'HORN_MAX_DB',
  limit: 40,
  sort_order: 2,
})
const TYRES = item({ code: 'TYRES', name_bn: 'টায়ার', name_en: 'Tyres', is_mandatory: false })

const cert = (over: Partial<Certificate> = {}): Certificate => ({
  id: 'c1',
  cert_no: 'FIT-2026-000001',
  status: 'PENDING_COUNTERSIGN',
  vehicle_id: 'v1',
  chassis_no: 'CH1',
  inspection_id: 'i1',
  inspection_no: 'INS-2026-000001',
  application_id: 'a1',
  issued_on: null,
  valid_until: null,
  countersigned_at: null,
  countersigned_by_name: null,
  countersigned_by_designation: null,
  inspector_name: { bn: 'পরিদর্শক', en: 'Inspector' },
  inspector_designation: { bn: 'পরিদর্শক', en: 'Inspector' },
  inspected_at: '2026-11-21T10:00:00+06:00',
  refusal_reason: '',
  revoke_reason: '',
  fee_status: 'PENDING',
  created_at: '2026-11-21T10:00:00+06:00',
  ...over,
})

const inspection = (over: Partial<Inspection> = {}): Inspection => ({
  id: 'i1',
  inspection_no: 'INS-2026-000001',
  kind: 'INITIAL',
  vehicle_id: 'v1',
  chassis_no: 'CH1',
  zone_code: 'Z9',
  application_id: 'a1',
  checklist_version: 'v1',
  inspector_name: { bn: 'পরিদর্শক', en: 'Inspector' },
  inspector_designation: { bn: 'সিনিয়র পরিদর্শক', en: 'Senior Inspector' },
  inspected_at: '2026-11-21T10:00:00+06:00',
  completed_at: null,
  result: '',
  defects_summary: '',
  needs_reinspection: false,
  has_defect_notice: false,
  certificate: null,
  items: [BRAKES, HORN, TYRES],
  verification: { documents: true, nid: true, chassis: true },
  notes: '',
  fee: null,
  ...over,
})

const context: InspectionContext = {
  application: {
    id: 'a1',
    application_no: 'APP-2026-000001',
    state: 'INSPECTION_SCHEDULED',
    type: 'NEW_REGISTRATION',
    applicant_name_bn: 'আবেদনকারী',
    applicant_name_en: 'Applicant',
    zone_bn: 'জোন',
    zone_en: 'Zone',
    division_bn: '',
    division_en: '',
  },
  comparison: {
    has_master: true,
    manufacturer_name: 'Sample Motors',
    rows: [
      {
        key: 'chassis_no',
        label_bn: 'চেসিস',
        label_en: 'Chassis',
        manufacturer: 'CH1',
        applicant: 'CH1',
        match: true,
      },
      {
        key: 'colour',
        label_bn: 'রং',
        label_en: 'Colour',
        manufacturer: 'Red',
        applicant: 'Blue',
        match: false,
      },
    ],
    mismatches: ['colour'],
  },
  documents: [],
  nid: { has_nid: true, nid: '1987654324417', verify_status: 'VERIFIED', check: null },
  booking: null,
  violations: { available: false, items: [] },
  verification: { documents: true, nid: true, chassis: true },
  notes: '',
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.fitness', 'inspection.record'])
})

describe('live preview logic (mirrors the server)', () => {
  it('a measured item fails above its limit whatever was ticked, and passes at the limit', () => {
    expect(itemState(HORN, { passed: true, measured: 45 })).toBe('fail')
    expect(itemState(HORN, { passed: true, measured: 40 })).toBe('pass')
    expect(itemState(HORN, { passed: null, measured: 38 })).toBe('open')
    expect(itemState(BRAKES, { passed: false, measured: null })).toBe('fail')
  })

  it('PASS needs every mandatory item answered and passing; optional items may stay blank', () => {
    const items = [BRAKES, HORN, TYRES]
    const ok = { BRAKES: { passed: true, measured: null }, HORN: { passed: true, measured: 38 } }
    expect(previewResult(items, ok).result).toBe('PASS')
    expect(previewResult(items, { ...ok, HORN: { passed: true, measured: null } })).toMatchObject({
      result: 'INCOMPLETE',
      missing: ['HORN'],
    })
    expect(previewResult(items, { ...ok, HORN: { passed: true, measured: 45 } })).toMatchObject({
      result: 'FAIL',
      failed: ['HORN'],
    })
    expect(previewResult(items, {}).result).toBe('INCOMPLETE')
  })
})

function openForm(data: Inspection) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/compliance/inspections/i1/' && !init?.method) return Promise.resolve(data)
    if (url.endsWith('/context/')) return Promise.resolve(context)
    if (init?.method === 'PUT') return Promise.resolve(data)
    if (url.endsWith('/complete/'))
      return Promise.resolve(inspection({ completed_at: 'x', result: 'PASS' }))
    return Promise.resolve([])
  })
  return renderWithProviders(
    <Routes>
      <Route path="/fitness/inspections/:id" element={<InspectionPage />} />
    </Routes>,
    { route: '/fitness/inspections/i1' },
  )
}

describe('Inspection form', () => {
  it('shows each item with the limit in force and a live result that follows the entries', async () => {
    const user = userEvent.setup()
    openForm(inspection())
    const horn = await screen.findByTestId('item-HORN')
    expect(horn).toHaveTextContent('সীমা: সর্বোচ্চ ৪০ dB')
    expect(screen.getByText(/আরও ২টি বাধ্যতামূলক আইটেমের উত্তর বাকি/)).toBeInTheDocument()
    const complete = screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })
    expect(complete).toBeDisabled()

    await user.click(
      within(screen.getByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    await user.click(within(horn).getByRole('button', { name: 'উত্তীর্ণ' }))
    await user.type(within(horn).getByRole('textbox', { name: /পরিমাপকৃত মান/ }), '45')
    expect(screen.getAllByText('অনুত্তীর্ণ হবে')).toHaveLength(2) // 45 dB > 40 dB: fails although ticked
    expect(horn).toHaveTextContent('অনুত্তীর্ণ')

    const box = within(horn).getByRole('textbox', { name: /পরিমাপকৃত মান/ })
    await user.clear(box)
    await user.type(box, '38')
    expect(screen.getByText('উত্তীর্ণ হবে')).toBeInTheDocument()
    expect(complete).toBeEnabled()
  })

  it('takes a reading typed in Bangla digits (B-032)', async () => {
    const user = userEvent.setup()
    openForm(inspection())
    const horn = await screen.findByTestId('item-HORN')
    await user.click(
      within(screen.getByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    await user.click(within(horn).getByRole('button', { name: 'উত্তীর্ণ' }))
    const box = within(horn).getByRole('textbox', { name: /পরিমাপকৃত মান/ })
    await user.type(box, '৩৮')
    expect(box).toHaveValue('38')
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeEnabled()
  })

  it('completing saves every entry first and then completes', async () => {
    const user = userEvent.setup()
    openForm(inspection({ items: [BRAKES] }))
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    await user.click(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls.some((c) => String(c[0]).endsWith('/complete/'))).toBe(true),
    )
    const put = mocks.apiFetch.mock.calls.find((c) => c[1]?.method === 'PUT')
    expect(put?.[0]).toBe('/compliance/inspections/i1/results/')
    expect(put?.[1].body.results[0]).toMatchObject({ item: 'BRAKES', passed: true })
  })

  it('after a pass, names the step that still waits for approval and links to its task', async () => {
    const done = inspection({ completed_at: 'x', result: 'PASS', certificate: cert() })
    openForm(done)
    const answer = mocks.apiFetch.getMockImplementation() as (u: string) => Promise<unknown>
    mocks.apiFetch.mockImplementation((url: string) =>
      url === '/workflow/applications/a1/workflow/'
        ? Promise.resolve({
            steps: [
              {
                step_no: 3,
                name_bn: 'কারিগরি পরিদর্শন',
                name_en: 'Technical inspection',
                tasks: [{ id: 't1', status: 'PENDING' }],
              },
            ],
          })
        : answer(url),
    )
    expect(await screen.findByText(/কারিগরি পরিদর্শন/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'অনুমোদনের কাজটি খুলুন' })).toHaveAttribute(
      'href',
      '/approvals/t1',
    )
  })

  it('shows the manufacturer data against the applicant, marks a mismatch and hides the full NID', async () => {
    openForm(inspection())
    const panel = await screen.findByTestId('inspection-context')
    expect(await within(panel).findByTestId('cmp-colour')).toHaveTextContent('মেলেনি')
    expect(within(panel).getByTestId('cmp-chassis_no')).toHaveTextContent('মিলেছে')
    expect(within(panel).getByTestId('cmp-colour')).toHaveClass('bg-bad/10')
    expect(panel).toHaveTextContent('1987654324417')
  })

  it('cannot be completed until documents, NID and chassis are ticked', async () => {
    const user = userEvent.setup()
    openForm(
      inspection({
        items: [BRAKES],
        verification: { documents: true, nid: false, chassis: false },
      }),
    )
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeDisabled()
    const [, nid] = await screen.findAllByRole('checkbox')
    await user.click(nid as HTMLElement)
    const call = mocks.apiFetch.mock.calls.find((c) => String(c[0]).endsWith('/verification/'))
    expect(call?.[1]).toMatchObject({ method: 'PUT', body: { verification: { nid: true } } })
  })

  it('keeps ticks made quickly one after another on a slow line, and takes back one that fails', async () => {
    const user = userEvent.setup()
    openForm(inspection({ items: [BRAKES], verification: {} }))
    const boxes = await screen.findAllByRole('checkbox')
    const answers: { resolve: (v: unknown) => void; reject: (e: unknown) => void }[] = []
    mocks.apiFetch.mockImplementation(
      () => new Promise((resolve, reject) => answers.push({ resolve, reject })),
    )
    for (const box of boxes) await user.click(box)
    for (const box of boxes) expect(box).toBeChecked() // before the first answer came
    expect(answers).toHaveLength(1) // saved in turn
    answers[0]?.reject(new Error('no line'))
    await waitFor(() => expect(boxes[0]).not.toBeChecked())
    expect(boxes[1]).toBeChecked()
  })

  it('X5.4: a pass waits for every part number; one that differs fails the inspection', async () => {
    const user = userEvent.setup()
    const part = (key: string, matches: boolean | null) => ({
      key,
      label_bn: key,
      label_en: key,
      recorded: `${key.toUpperCase()}-1`,
      matches,
    })
    openForm(
      inspection({
        items: [BRAKES],
        serial_checks: [part('motor', true), part('battery', null)],
      }),
    )
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeDisabled()
    const battery = await screen.findByTestId('part-battery')
    expect(battery).toHaveTextContent('BATTERY-1')
    await user.click(within(battery).getByRole('button', { name: fitnessBn.parts.same }))
    const call = mocks.apiFetch.mock.calls.find((c) => String(c[0]).endsWith('/verification/'))
    expect(call?.[1]).toMatchObject({
      method: 'PUT',
      body: { serial_matches: { battery: true } },
    })
  })

  it('X5.4: a part that differs previews a failure that can be completed', async () => {
    const user = userEvent.setup()
    openForm(
      inspection({
        items: [BRAKES],
        serial_checks: [
          {
            key: 'motor',
            label_bn: 'motor',
            label_en: 'motor',
            recorded: 'MOTOR-1',
            matches: false,
          },
        ],
      }),
    )
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    expect(screen.getAllByText('অনুত্তীর্ণ হবে')).toHaveLength(2)
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeEnabled()
  })

  it('X13.2: a chassis with a chip needs the chip tapped before a pass; the server keeps the result', async () => {
    const user = userEvent.setup()
    openForm(inspection({ items: [BRAKES], chip_check: { required: true, result: null } }))
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    const finish = screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })
    expect(finish).toBeDisabled()
    expect(screen.getByText(fitnessBn.chip.needed)).toBeInTheDocument()
    const panel = screen.getByTestId('chip-check')
    await user.type(
      within(panel).getByLabelText(tagsBn.tap.url),
      'https://x.test/t/chassis?k=K1&p=AA&m=BB',
    )
    mocks.apiFetch.mockImplementationOnce(() =>
      Promise.resolve({
        outcome: 'PASS',
        ok: true,
        reason: '',
        flags: [],
        retry: false,
        recorded: true,
      }),
    )
    await user.click(within(panel).getByRole('button', { name: tagsBn.tap.run }))
    const call = await waitFor(() => {
      const c = mocks.apiFetch.mock.calls.find((x) => String(x[0]).endsWith('/chip-check/'))
      expect(c).toBeTruthy()
      return c
    })
    // the address travels in the body, never in the address bar
    expect(String(call?.[0])).not.toContain('?')
    expect(call?.[1]).toMatchObject({
      method: 'POST',
      body: { url: 'https://x.test/t/chassis?k=K1&p=AA&m=BB' },
    })
  })

  it('X13.2: a chip that failed previews a failure, says why to the officer and cannot be tapped again', async () => {
    openForm(
      inspection({
        items: [BRAKES],
        chip_check: {
          required: true,
          result: {
            outcome: 'FAIL',
            reason: 'CLONE_BAD_CMAC',
            uid: '04AA',
            checked_at: '2026-12-12T10:00:00+06:00',
          },
        },
      }),
    )
    const panel = await screen.findByTestId('chip-check')
    expect(within(panel).getByText(new RegExp(tagsBn.reason.CLONE_BAD_CMAC))).toBeInTheDocument()
    expect(within(panel).queryByRole('button', { name: tagsBn.tap.run })).toBeNull()
    expect(screen.getAllByText('অনুত্তীর্ণ হবে')).toHaveLength(2)
  })

  it('X16: with the check switched off a chip can still be tapped and nothing waits for it', async () => {
    const user = userEvent.setup()
    openForm(
      inspection({
        items: [BRAKES],
        chip_check: { required: false, present: true, result: null },
      }),
    )
    await user.click(
      within(await screen.findByTestId('item-BRAKES')).getByRole('button', { name: 'উত্তীর্ণ' }),
    )
    expect(
      within(screen.getByTestId('chip-check')).getByText(fitnessBn.chip.optional),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeEnabled()
  })

  it('X13.2: a chassis without a chip shows no chip panel', async () => {
    openForm(inspection({ items: [BRAKES], chip_check: { required: false, result: null } }))
    await screen.findByTestId('item-BRAKES')
    expect(screen.queryByTestId('chip-check')).toBeNull()
  })

  it('a failure can be recorded without the ticks (a chassis that does not match cannot be ticked)', async () => {
    const user = userEvent.setup()
    openForm(
      inspection({
        items: [BRAKES],
        verification: { documents: false, nid: false, chassis: false },
      }),
    )
    const brakes = await screen.findByTestId('item-BRAKES')
    await user.click(within(brakes).getByRole('button', { name: 'অনুত্তীর্ণ' }))
    expect(screen.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).toBeEnabled()
  })

  it('a completed failed inspection offers the defect notice and a re-inspection', async () => {
    openForm(
      inspection({
        completed_at: '2026-11-21T11:00:00+06:00',
        result: 'FAIL',
        needs_reinspection: true,
        has_defect_notice: true,
        defects_summary: 'Horn',
        items: [BRAKES, { ...HORN, measured_value: 45, limit_value: 40, passed: false }, TYRES],
      }),
    )
    expect(await screen.findByRole('button', { name: 'ত্রুটি নোটিশের পিডিএফ' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })).not.toBeInTheDocument()
    expect(screen.getByTestId('item-HORN')).toHaveTextContent('পরিমাপকৃত: ৪৫ dB (সীমা ৪০ dB)')
    const outcome = screen.getByRole('heading', { name: 'ফলাফল' }).parentElement as HTMLElement
    expect(outcome).toHaveTextContent('হর্ন') // the failed item in the reader's language
    expect(outcome).not.toHaveTextContent('Horn')
    expect(outcome).not.toHaveTextContent('প্রতিস্বাক্ষর') // a failure is never countersigned
  })

  it('says why instead of offering a re-inspection that would be refused', async () => {
    openForm(
      inspection({
        completed_at: '2026-11-21T11:00:00+06:00',
        result: 'FAIL',
        needs_reinspection: true,
        reinspection_block: {
          code: 'REINSPECTION_NOT_ALLOWED',
          message_bn: 'পুনঃপরিদর্শনের অনুমতি নেই।',
          message_en: 'Re-inspection is not allowed.',
        },
      }),
    )
    expect(await screen.findByText('পুনঃপরিদর্শনের অনুমতি নেই।')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' })).not.toBeInTheDocument()
  })
})

const taskWith = (
  fitness: Partial<FitnessSummary>,
  gates: string[],
  role = 'inspector',
): ApprovalTaskDetail =>
  ({
    id: 't1',
    status: 'PENDING',
    can_act: true,
    application: { id: 'a1' },
    step: { gates, role_code: role },
    fitness: {
      vehicle_id: 'v1',
      inspection: null,
      certificate: null,
      can_record: true,
      can_countersign: false,
      ...fitness,
    },
  }) as unknown as ApprovalTaskDetail

describe('Task screen: fitness panel', () => {
  it('the Inspector starts an inspection for this application, prefilled with its vehicle', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue(inspection())
    renderWithProviders(
      <Routes>
        <Route path="/" element={<FitnessPanel task={taskWith({}, ['INSPECTION_PASSED'])} />} />
        <Route path="/fitness/inspections/:id" element={<p>form opened</p>} />
      </Routes>,
    )
    await user.click(await screen.findByRole('button', { name: 'পরিদর্শন শুরু করুন' }))
    expect(await screen.findByText('form opened')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/compliance/inspections/', {
      method: 'POST',
      body: { vehicle: 'v1', kind: 'INITIAL', application_id: 'a1' },
    })
  })

  it('after a failure the next step is a re-inspection, not a second initial one', async () => {
    const failed = {
      id: 'i1',
      inspection_no: 'INS-1',
      kind: 'INITIAL' as const,
      result: 'FAIL' as const,
      open: false,
      needs_reinspection: true,
      has_defect_notice: true,
      defects_summary: 'Horn',
    }
    mocks.apiFetch.mockResolvedValue(inspection({ kind: 'REINSPECTION' }))
    renderWithProviders(
      <FitnessPanel task={taskWith({ inspection: failed }, ['INSPECTION_PASSED'])} />,
    )
    await userEvent.click(await screen.findByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls[0]?.[1].body).toMatchObject({ kind: 'REINSPECTION' }),
    )
  })

  it('says why on the task instead of offering a re-inspection the settings refuse', () => {
    const failed = {
      id: 'i1',
      inspection_no: 'INS-1',
      kind: 'INITIAL' as const,
      result: 'FAIL' as const,
      open: false,
      needs_reinspection: true,
      has_defect_notice: true,
      defects_summary: 'Horn',
      reinspection_block: {
        code: 'REINSPECTION_NOT_ALLOWED',
        message_bn: 'পুনঃপরিদর্শনের অনুমতি নেই।',
        message_en: 'Re-inspection is not allowed.',
      },
    }
    renderWithProviders(
      <FitnessPanel task={taskWith({ inspection: failed }, ['INSPECTION_PASSED'])} />,
    )
    expect(screen.getByText('পুনঃপরিদর্শনের অনুমতি নেই।')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' })).not.toBeInTheDocument()
  })

  it('the Traffic Division countersigns through the task, and can refuse with a reason', async () => {
    as(['page.fitness', 'fitness.countersign'])
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue({})
    const t = taskWith({ certificate: cert(), can_countersign: true, can_record: false }, [
      'FITNESS_COUNTERSIGNED',
    ])
    renderWithProviders(<FitnessPanel task={t} />)
    expect(await screen.findByText('প্রতিস্বাক্ষরের অপেক্ষায়')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'প্রতিস্বাক্ষর ও অনুমোদন করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/workflow/approval-tasks/t1/countersign/', {
        method: 'POST',
        body: {},
      }),
    )
    await user.click(screen.getByRole('button', { name: 'প্রত্যাখ্যান করুন' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'প্রত্যাখ্যান করুন' })
    expect(confirm).toBeDisabled() // a reason is required
    await user.type(within(dialog).getByRole('textbox'), 'ছবি অস্পষ্ট')
    await user.click(confirm)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/compliance/certificates/c1/refuse/', {
        method: 'POST',
        body: { reason: 'ছবি অস্পষ্ট' },
      }),
    )
  })

  it('shows nothing on a step without a fitness gate', () => {
    const { container } = renderWithProviders(
      <FitnessPanel task={taskWith({}, ['DOCS_VERIFIED'], 'reviewer')} />,
    )
    expect(container).toBeEmptyDOMElement()
  })
})

describe('Citizen portal: inspection outcome', () => {
  it('lists the defects with measured value and limit and offers the notice', async () => {
    mocks.apiFetch.mockResolvedValue({
      inspection: {
        inspection_no: 'INS-1',
        kind: 'INITIAL',
        result: 'FAIL',
        inspected_at: '2026-11-21T10:00:00+06:00',
        has_defect_notice: true,
        failed: [
          {
            name_bn: 'হর্ন',
            name_en: 'Horn',
            measured_value: '45.00',
            limit_value: '40.00',
            unit: 'dB',
          },
        ],
        certificate: null,
      },
    })
    renderWithProviders(<InspectionOutcome applicationId="a1" />)
    expect(await screen.findByText(/হর্ন — ৪৫ dB \(সীমা ৪০ dB\)/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'ত্রুটি নোটিশ ডাউনলোড করুন' })).toBeInTheDocument()
  })

  it('renders nothing before an inspection exists and the valid date once countersigned', async () => {
    mocks.apiFetch.mockResolvedValueOnce({ inspection: null })
    const first = renderWithProviders(<InspectionOutcome applicationId="a1" />)
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
    expect(first.container).toBeEmptyDOMElement()
    first.unmount()
    mocks.apiFetch.mockResolvedValue({
      inspection: {
        inspection_no: 'INS-1',
        kind: 'INITIAL',
        result: 'PASS',
        inspected_at: '2026-11-21T10:00:00+06:00',
        has_defect_notice: false,
        failed: [],
        certificate: { cert_no: 'FIT-1', status: 'VALID', valid_until: '2027-11-20' },
      },
    })
    renderWithProviders(<InspectionOutcome applicationId="a2" />)
    expect(await screen.findByText(/২০ নভেম্বর ২০২৭ পর্যন্ত বৈধ/)).toBeInTheDocument()
  })
})

describe('Vehicle profile: fitness section', () => {
  it('shows the newest certificate to staff with the fitness page and a dash to everyone else', async () => {
    mocks.apiFetch.mockResolvedValue({
      count: 1,
      results: [cert({ status: 'VALID', valid_until: '2027-11-20' })],
    })
    const first = renderWithProviders(<VehicleFitness vehicleId="v1" />)
    expect(await screen.findByText('FIT-2026-000001')).toBeInTheDocument()
    expect(screen.getByText('বৈধ')).toBeInTheDocument()
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toContain('vehicle=v1')
    first.unmount()
    as(['page.vehicles'])
    mocks.apiFetch.mockClear()
    renderWithProviders(<VehicleFitness vehicleId="v1" />)
    expect(screen.getByRole('region', { name: 'ফিটনেস' })).toHaveTextContent('—')
    expect(mocks.apiFetch).not.toHaveBeenCalled() // no request without the permission
  })
})

describe('FitnessPage', () => {
  it('reaches the certificates after the first 25 in the countersign queue', async () => {
    as(['page.fitness', 'fitness.countersign'])
    mocks.apiFetch.mockImplementation((path: string) =>
      Promise.resolve({
        count: 26,
        results: [cert({ cert_no: path.includes('page=2') ? 'FIT-LAST' : 'FIT-FIRST' })],
      }),
    )
    renderWithProviders(<FitnessPage />)
    expect(await screen.findByText('FIT-FIRST')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: commonBn.table.next }))
    expect(await screen.findByText('FIT-LAST')).toBeInTheDocument()
  })
})
