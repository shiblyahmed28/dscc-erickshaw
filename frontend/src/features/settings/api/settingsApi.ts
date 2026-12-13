import type { ModuleCode } from '@/apps/officer/menu'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { CITY_QUERY_KEY } from '@/shared/city/city'
import type {
  CalendarYear,
  ChangeInput,
  FeeRow,
  FeeVersion,
  ImportReport,
  Plan,
  RuleRow,
  RuleVersion,
  TaxOverview,
  TaxPreview,
  TaxVersion,
} from '../types'

const stale = 30_000

function useInvalidate(key: string) {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: [key] })
}

interface PlanResult<T> {
  plan: Plan
  rule?: T | null
  fee?: T | null
  setting?: T | null
}

const dry = (path: string) => `${path}${path.includes('?') ? '&' : '?'}dry_run=true`

// ------------------------------------------------------------------ rules

export function useRules() {
  return useQuery({
    queryKey: ['settings', 'rules'],
    queryFn: () => apiFetch<RuleRow[]>('/core/rules/'),
    staleTime: stale,
  })
}

export function useRuleHistory(code: string | null) {
  return useQuery({
    queryKey: ['settings', 'rules', code, 'history'],
    queryFn: () => apiFetch<RuleVersion[]>(`/core/rules/${code}/history/`),
    enabled: !!code,
  })
}

export interface RuleChange extends ChangeInput {
  value: unknown
}

/** Dry-run and real calls for rules; each returns the server's plan. */
export function useRuleActions() {
  const invalidate = useInvalidate('settings')
  const run = async (path: string, method: string, body: unknown, dryRun: boolean) => {
    const res = await apiFetch<PlanResult<RuleVersion>>(dryRun ? dry(path) : path, { method, body })
    if (!dryRun) await invalidate()
    return res
  }
  return {
    change: (code: string, body: RuleChange, dryRun: boolean) =>
      run(`/core/rules/${code}/versions/`, 'POST', body, dryRun),
    edit: (id: string, body: Partial<RuleChange> & { reason: string }, dryRun: boolean) =>
      run(`/core/rules/versions/${id}/`, 'PATCH', body, dryRun),
    remove: (id: string, reason: string, dryRun: boolean) =>
      run(`/core/rules/versions/${id}/`, 'DELETE', { reason }, dryRun),
  }
}

// ------------------------------------------------------------------ fees

export function useFees() {
  return useQuery({
    queryKey: ['settings', 'fees'],
    queryFn: () => apiFetch<FeeRow[]>('/finance/fee-types/'),
    staleTime: stale,
  })
}

export function useFeeHistory(code: string | null) {
  return useQuery({
    queryKey: ['settings', 'fees', code, 'history'],
    queryFn: () => apiFetch<FeeVersion[]>(`/finance/fee-types/${code}/versions/`),
    enabled: !!code,
  })
}

export interface FeeChange extends ChangeInput {
  amount: string
  is_active?: boolean | null
  vat_applicable?: boolean
  tax_applicable?: boolean
}

export interface NumberFormat {
  /** The next version when a change from a later day is scheduled. */
  next?: ({ effective_from: string } & Record<string, unknown>) | null
  use_city_prefix: boolean
  city_prefix_bn: string
  city_prefix_en: string
  zone_part_mode: 'BANGLA_LETTER' | 'ZONE_NUMBER' | 'FIXED' | 'NONE'
  zone_fixed_bn: string
  zone_fixed_en: string
  separator: string
  serial_digits: number
  serial_limit: number
  label_bn: string
}

export function useNumberFormat() {
  return useQuery({
    queryKey: ['settings', 'number-format'],
    queryFn: () => apiFetch<NumberFormat>('/fleet/number-format/'),
    staleTime: stale,
  })
}

export function useSaveNumberFormat() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: Partial<NumberFormat> & { effective_from?: string }) =>
      apiFetch<NumberFormat>('/fleet/number-format/', { method: 'PUT', body: b }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['settings', 'number-format'] }),
  })
}

export interface NumberPreview {
  bn: string
  en: string
  serial_limit: number
  today_bn: string
  today_gregorian_bn: string
}

/** What a number looks like with these settings (nothing is saved). */
export function useNumberPreview(body: Record<string, unknown>) {
  return useQuery({
    queryKey: ['settings', 'number-format', 'preview', body],
    queryFn: () =>
      apiFetch<NumberPreview>('/fleet/number-format/preview/', { method: 'POST', body }),
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useTax() {
  return useQuery({
    queryKey: ['settings', 'tax'],
    queryFn: () => apiFetch<TaxOverview>('/finance/tax/'),
    staleTime: stale,
  })
}

export interface TaxChange extends ChangeInput {
  vat_rate: string
  tax_mode: 'PERCENT' | 'FIXED'
  tax_value: string
  vat_label_bn: string
  vat_label_en: string
  tax_label_bn: string
  tax_label_en: string
  show_tax_when_zero: boolean
}

export function useTaxActions() {
  const invalidate = useInvalidate('settings')
  const run = async (path: string, method: string, body: unknown, dryRun: boolean) => {
    const res = await apiFetch<PlanResult<TaxVersion>>(dryRun ? dry(path) : path, {
      method,
      body,
    })
    if (!dryRun) await invalidate()
    return res
  }
  return {
    change: (body: TaxChange, dryRun: boolean) => run('/finance/tax/', 'POST', body, dryRun),
    remove: (id: string, reason: string, dryRun: boolean) =>
      run(`/finance/tax/versions/${id}/`, 'DELETE', { reason }, dryRun),
  }
}

export function previewTax(body: {
  amount: string
  quantity: number
  vat_rate: string
  tax_mode: string
  tax_value: string
  vat_applicable: boolean
  tax_applicable: boolean
}) {
  return apiFetch<TaxPreview>('/finance/tax/preview/', { method: 'POST', body })
}

export function useFeeActions() {
  const invalidate = useInvalidate('settings')
  const run = async (path: string, method: string, body: unknown, dryRun: boolean) => {
    const res = await apiFetch<PlanResult<FeeVersion>>(dryRun ? dry(path) : path, { method, body })
    if (!dryRun) await invalidate()
    return res
  }
  return {
    change: (code: string, body: FeeChange, dryRun: boolean) =>
      run(`/finance/fee-types/${code}/versions/`, 'POST', body, dryRun),
    edit: (id: string, body: Partial<FeeChange> & { reason: string }, dryRun: boolean) =>
      run(`/finance/fee-types/versions/${id}/`, 'PATCH', body, dryRun),
    remove: (id: string, reason: string, dryRun: boolean) =>
      run(`/finance/fee-types/versions/${id}/`, 'DELETE', { reason }, dryRun),
  }
}

// ------------------------------------------------------------------ calendar

export function useCalendar(year: number) {
  return useQuery({
    queryKey: ['settings', 'calendar', year],
    queryFn: () => apiFetch<CalendarYear>(`/core/calendar/?year=${year}`),
    staleTime: stale,
  })
}

export interface DayBody {
  is_working_day: boolean
  note_bn: string
  note_en: string
  reason: string
}

export function useCalendarActions() {
  const invalidate = useInvalidate('settings')
  return {
    setDay: async (day: string, body: DayBody) => {
      const res = await apiFetch<{ is_working_day: boolean }>(`/core/calendar/${day}/`, {
        method: 'PUT',
        body,
      })
      await invalidate()
      return res
    },
    clearDay: async (day: string, reason: string) => {
      const res = await apiFetch<{ is_working_day: boolean }>(`/core/calendar/${day}/`, {
        method: 'DELETE',
        body: { reason },
      })
      await invalidate()
      return res
    },
    importCsv: async (fileId: string, commit: boolean, reason: string) => {
      const res = await apiFetch<ImportReport>('/core/calendar/import/', {
        method: 'POST',
        body: { file_id: fileId, commit, reason },
      })
      if (commit) await invalidate()
      return res
    },
  }
}

export function useWorkingDaysMutation() {
  return useMutation({
    mutationFn: ({ from, n }: { from: string; n: number }) =>
      apiFetch<{ from: string; n: number; result: string }>(
        `/core/calendar/working-days/?from=${from}&n=${n}`,
      ),
  })
}

// ------------------------------------------------------------------ plate layout (R5.2)

export interface PlateLayout {
  background: string
  size: 'A5' | 'A4' | 'CUSTOM'
  custom_width_mm: number
  custom_height_mm: number
  vehicle_label: string
  show_dates: string[]
  size_mm: [number, number]
  date_keys: string[]
}

export function usePlateLayout() {
  return useQuery({
    queryKey: ['settings', 'plate'],
    queryFn: () => apiFetch<PlateLayout>('/fleet/plate-settings/'),
    staleTime: stale,
  })
}

export type PlateLayoutInput = Partial<Omit<PlateLayout, 'size_mm' | 'date_keys'>>

export function useSavePlateLayout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: PlateLayoutInput) =>
      apiFetch<PlateLayout>('/fleet/plate-settings/', { method: 'PUT', body: b }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['settings', 'plate'] }),
  })
}

/** A sample plate PDF (base64) with these unsaved settings. */
export function usePlatePreview() {
  return useMutation({
    mutationFn: (b: PlateLayoutInput) =>
      apiFetch<{ pdf_base64: string }>('/fleet/plate-settings/preview/', {
        method: 'POST',
        body: b,
      }),
  })
}

// ------------------------------------------------------------------ registration card (R5.3)

export interface CardSettings {
  background: string
  size: 'A6' | 'CR80'
  show_dates: string[]
  crop_marks: boolean
  size_mm: [number, number]
  date_keys: string[]
  sizes: string[]
  rules: string
  rules_is_draft: boolean
  rules_max_chars: number
  rules_font_pt: number
  rules_fit: boolean
}

export type CardSettingsInput = Partial<
  Pick<CardSettings, 'background' | 'size' | 'show_dates' | 'crop_marks' | 'rules'>
>

export function useCardSettings() {
  return useQuery({
    queryKey: ['settings', 'card'],
    queryFn: () => apiFetch<CardSettings>('/fleet/card-settings/'),
    staleTime: stale,
  })
}

export function useSaveCardSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: CardSettingsInput) =>
      apiFetch<CardSettings>('/fleet/card-settings/', { method: 'PUT', body: b }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['settings', 'card'] }),
  })
}

/** A sample two-page card (base64) with these unsaved settings. */
export function useCardPreview() {
  return useMutation({
    mutationFn: (b: CardSettingsInput) =>
      apiFetch<{ pdf_base64: string }>('/fleet/card-settings/preview/', {
        method: 'POST',
        body: b,
      }),
  })
}

// ------------------------------------------------------------------ master settings (W1.2)

export type SettingOwner = 'DSCC' | 'POLICE' | 'SYSTEM'
export type SettingType = 'bool' | 'int' | 'decimal' | 'text' | 'json' | 'choice'

export interface SettingVersion {
  id: string
  value: unknown
  effective_from: string
  effective_to: string | null
  reason: string
  changed_by: string | null
  /** X16: who changed it, for the chassis switches' "last changed by" line. */
  changed_by_name_bn?: string
  changed_by_name_en?: string
  changed_at: string
}

export interface SettingEntry {
  key: string
  /** The module of its group (REVISION_X §4): the settings tab it is shown on. */
  module: ModuleCode
  owner: SettingOwner
  group: string
  type: SettingType
  default: unknown
  label_bn: string
  label_en: string
  help_bn: string
  help_en: string
  permission: string
  choices: string[]
  minimum: number | null
  maximum: number | null
  managed: boolean
  editor: string
  item: string
  /** X16: a chassis protection switch, and the switch that must be on for this one to apply. */
  protection?: boolean
  depends_on?: string
  value: unknown
  current: SettingVersion | null
  next: SettingVersion | null
}

export interface SettingsOverview {
  owners: SettingOwner[]
  settings: SettingEntry[]
}

export function useSettingsOverview() {
  return useQuery({
    queryKey: ['settings', 'registry'],
    queryFn: () => apiFetch<SettingsOverview>('/core/settings/'),
    staleTime: stale,
  })
}

export function useSettingHistory(key: string | null) {
  return useQuery({
    queryKey: ['settings', 'registry', key, 'history'],
    queryFn: () =>
      apiFetch<SettingEntry & { versions: SettingVersion[] }>(`/core/settings/${key}/history/`),
    enabled: !!key,
  })
}

/** Dry-run and real changes of one registry setting; each returns the server's plan. */
export function useSettingActions(key: string) {
  const invalidate = useInvalidate('settings')
  const qc = useQueryClient()
  const run = async (value: unknown, input: ChangeInput, dryRun: boolean) => {
    const path = `/core/settings/${key}/versions/`
    const res = await apiFetch<{ plan: Plan }>(dryRun ? dry(path) : path, {
      method: 'POST',
      body: { value, effective_from: input.effective_from, reason: input.reason },
    })
    if (!dryRun) {
      await invalidate()
      // a city setting (name, logo, map) is read by every page through the public city query
      await qc.invalidateQueries({ queryKey: CITY_QUERY_KEY })
    }
    return res.plan
  }
  return {
    preview: (value: unknown, input: ChangeInput) => run(value, input, true),
    change: (value: unknown, input: ChangeInput) => run(value, input, false),
  }
}
