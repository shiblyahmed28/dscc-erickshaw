import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'
import { refreshLicenceWork } from '@/features/licenceApps/api/refresh'

type S = components['schemas']
export type ChecklistKind = S['ChecklistKindEnum']
export type ChecklistRun = S['ChecklistRun']
export type ChecklistTemplate = S['ChecklistTemplate']
export type ChecklistSection = S['ChecklistSectionShape']
export type ChecklistItem = S['ChecklistItemShape']
export type ChecklistItemType = S['ChecklistItemTypeEnum']

export const KINDS: ChecklistKind[] = [
  'FACTORY',
  'MODEL_TEST',
  'DL_EXAM',
  'GARAGE_SITE',
  'CHARGING_SITE',
]

export interface Answer {
  yes: boolean | null
  number: string | null
  text: string
  remarks: string
  photo: string | null
  passed?: boolean | null
  points?: string | null
}

/** The run detail, with its loosely typed maps given their shapes. */
export type ChecklistRunDetail = Omit<S['ChecklistRunDetail'], 'answers' | 'limits' | 'summary'> & {
  answers: Record<string, Answer>
  limits: Record<string, { min: string | null; max: string | null }>
  summary: {
    pass_mark?: string | null
    sections?: { code: string; percent: string; pass_mark: string | null; passed: boolean }[]
  }
}

const ROOT = '/licensing'

export function useRuns(application?: string) {
  const p = new URLSearchParams()
  if (application) p.set('application', application)
  return useQuery({
    queryKey: ['checklists', 'runs', application ?? 'all'],
    queryFn: () => listAll<ChecklistRun>(`${ROOT}/checklist-runs/`, p),
  })
}

export function useRun(id: string) {
  return useQuery({
    queryKey: ['checklists', 'run', id],
    queryFn: () => apiFetch<ChecklistRunDetail>(`${ROOT}/checklist-runs/${id}/`),
    enabled: Boolean(id),
  })
}

export function useCurrentTemplates() {
  return useQuery({
    queryKey: ['checklists', 'templates'],
    queryFn: () =>
      listAll<ChecklistTemplate>(
        `${ROOT}/checklist-templates/`,
        new URLSearchParams({ current: '1' }),
      ),
  })
}

export function useStartRun() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { application: string; kind: ChecklistKind }) =>
      apiFetch<ChecklistRunDetail>(`${ROOT}/checklist-runs/`, { method: 'POST', body }),
    onSuccess: () => refreshLicenceWork(qc),
  })
}

export type AnswerBody = Omit<Answer, 'passed' | 'points'> & { item: string }

export function useRunActions(id: string) {
  const qc = useQueryClient()
  const done = () => refreshLicenceWork(qc)
  return {
    save: useMutation({
      mutationFn: (answers: AnswerBody[]) =>
        apiFetch<ChecklistRunDetail>(`${ROOT}/checklist-runs/${id}/answers/`, {
          method: 'PUT',
          body: { answers },
        }),
      onSuccess: done,
    }),
    sign: useMutation({
      mutationFn: () =>
        apiFetch<ChecklistRunDetail>(`${ROOT}/checklist-runs/${id}/sign/`, { method: 'POST' }),
      onSuccess: done,
    }),
  }
}

export function openChecklistPdf(id: string): Promise<void> {
  return apiFetch<{ url: string }>(`${ROOT}/checklist-runs/${id}/pdf/`).then(({ url }) => {
    window.open(url, '_blank', 'noopener')
  })
}

export interface PublishBody {
  kind: ChecklistKind
  name_bn: string
  name_en: string
  pass_percent: string | null
  pass_setting: string
  sections: ChecklistSection[]
}

export function usePublishTemplate() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: PublishBody) =>
      apiFetch<ChecklistTemplate>(`${ROOT}/checklist-templates/`, { method: 'POST', body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['checklists', 'templates'] }),
  })
}
