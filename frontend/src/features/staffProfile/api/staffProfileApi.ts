import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Posting, ProfileBody, Signatory, StaffProfile } from '../types'

const KEY = ['staff-profile']

/** Which API serves the profile: the caller's own, or one user's (admin). */
const base = (userId?: string) => (userId ? `/iam/users/${userId}/profile` : '/iam/me/profile')

export function useStaffProfile(userId?: string) {
  return useQuery({
    queryKey: [...KEY, userId ?? 'me'],
    queryFn: () => apiFetch<StaffProfile>(`${base(userId)}/`),
  })
}

export function useUpdateProfile(userId?: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ProfileBody) =>
      apiFetch<StaffProfile>(`${base(userId)}/`, { method: 'PATCH', body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: KEY })
      void qc.invalidateQueries({ queryKey: ['iam'] })
    },
  })
}

export function useSetPhoto(userId?: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (fileId: string) =>
      apiFetch<StaffProfile>(`${base(userId)}/photo/`, {
        method: 'PUT',
        body: { file_id: fileId },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useSetSignature(userId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (fileId: string | null) =>
      fileId
        ? apiFetch<StaffProfile>(`${base(userId)}/signature/`, {
            method: 'PUT',
            body: { file_id: fileId },
          })
        : apiFetch<StaffProfile>(`${base(userId)}/signature/`, { method: 'DELETE' }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: KEY })
      void qc.invalidateQueries({ queryKey: ['iam'] })
    },
  })
}

export interface PostingBody {
  office_id: string
  from_date: string
  to_date: string | null
  designation_bn: string
  designation_en: string
  order_no: string
}

export function useAddPosting(userId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: PostingBody) =>
      apiFetch<Posting>(`/iam/users/${userId}/postings/`, { method: 'POST', body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: KEY })
      void qc.invalidateQueries({ queryKey: ['iam'] })
    },
  })
}

export function useSignatory() {
  return useQuery({
    queryKey: ['signatory'],
    queryFn: () => apiFetch<Signatory>('/iam/signatory/'),
  })
}

export function useSaveSignatory() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Record<string, string | null>) =>
      apiFetch<Signatory>('/iam/signatory/', { method: 'PUT', body }),
    onSuccess: (data) => qc.setQueryData(['signatory'], data),
  })
}
