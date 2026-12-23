import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** The counter entry of a garage and charging point licence application (X7.1): what the data
 * entry operator types and what the server sends back. */
export interface CounterApplicant {
  nid: string
  name_bn: string
  name_en?: string
  father_name?: string
  mother_name?: string
  date_of_birth: string
  mobile?: string
  email?: string
}

/** What the counter entry returns: the application, its number, its state and the papers it
 * still waits for (the server's own common payload). */
export interface CounterApplication {
  id: string
  type: string
  application_no: string
  state: string
  state_label: { bn: string; en: string }
  form_open: boolean
  sections: Record<string, Record<string, unknown>>
  required_documents: { key: string; doc_type: string; required: boolean; missing: boolean }[]
  documents: { id: string; key: string; doc_type: string; status: string; file_name: string }[]
  invoices: { id: string; invoice_no: string; status: string; total: string; codes: string[] }[]
}

const ROOT = '/garage/counter/applications/'

/** Register the applicant at the counter: the application is created and its fee is invoiced
 * (the fee is first — the form opens after the payment). */
export function useCreateCounterApplication() {
  const qc = useQueryClient()
  return useMutation({
    // the server reads the applicant's fields at the top level, not under `applicant` (B-046)
    mutationFn: ({ applicant }: { applicant: CounterApplicant }) =>
      apiFetch<CounterApplication>(ROOT, { method: 'POST', body: applicant }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['garage'] }),
  })
}

/** Store the form the officer fills at the counter (the form is open after the payment). */
export function useSaveCounterForm() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({
      applicationId,
      sections,
    }: {
      applicationId: string
      sections: Record<string, Record<string, unknown>>
    }) =>
      apiFetch<CounterApplication>(`${ROOT}${applicationId}/form/`, {
        method: 'POST',
        body: { sections },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['garage'] }),
  })
}

/** Attach the papers the applicant brought to the counter application. */
export function useAttachCounterDocuments() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({
      applicationId,
      documents,
    }: {
      applicationId: string
      documents: Record<string, string[]>
    }) =>
      apiFetch<CounterApplication>(`${ROOT}${applicationId}/documents/`, {
        method: 'POST',
        body: { documents },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['garage'] }),
  })
}

/** Submit the counter application (the application fee must be paid first). */
export function useSubmitCounterApplication() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (applicationId: string) =>
      apiFetch<CounterApplication>(`${ROOT}${applicationId}/submit/`, {
        method: 'POST',
        body: {},
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['garage'] }),
  })
}

/** The operator's own counter applications that still wait for the submit (G-017). */
export function useCounterDrafts() {
  return useQuery({
    queryKey: ['garage', 'counter-drafts'],
    queryFn: () =>
      apiFetch<(CounterApplication & { applicant_name_bn: string; applicant_name_en: string })[]>(
        ROOT,
      ),
  })
}
