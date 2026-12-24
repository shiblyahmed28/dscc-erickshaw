import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { refreshLicenceWork } from '@/features/licenceApps/api/refresh'

type S = components['schemas']
export type Committee = S['Committee']
export type CommitteeCandidate = S['CommitteeCandidate']
export type CommitteeRound = S['CommitteeRound']
export type CommitteeRoundDetail = S['CommitteeRoundDetail']
export type SeatRole = S['CommitteeSeatInput']['role']
export type CommitteePurpose = Committee['purpose']
export type VoteChoice = S['CommitteeVoteInput']['choice']

export const PURPOSES: CommitteePurpose[] = ['MANUFACTURER', 'MODEL']
export const SEAT_ROLES: SeatRole[] = ['CHAIR', 'SECRETARY', 'MEMBER']
export const CHOICES: VoteChoice[] = ['APPROVE', 'RETURN', 'REJECT']

const ROOT = '/licensing'

export function useCommittees() {
  return useQuery({
    queryKey: ['committees', 'list'],
    queryFn: () => listAll<Committee>(`${ROOT}/committees/`),
  })
}

export function useCandidates() {
  return useQuery({
    queryKey: ['committees', 'candidates'],
    queryFn: () => apiFetch<CommitteeCandidate[]>(`${ROOT}/committee-candidates/`),
  })
}

export function useRounds(filters: { status?: string; application?: string }) {
  const p = new URLSearchParams()
  if (filters.status) p.set('status', filters.status)
  if (filters.application) p.set('application', filters.application)
  return useQuery({
    queryKey: ['committees', 'rounds', p.toString()],
    queryFn: () => listAll<CommitteeRound>(`${ROOT}/committee-rounds/`, p),
  })
}

export function useRound(id: string) {
  return useQuery({
    queryKey: ['committees', 'round', id],
    queryFn: () => apiFetch<CommitteeRoundDetail>(`${ROOT}/committee-rounds/${id}/`),
    enabled: Boolean(id),
  })
}

export function useCommitteeActions() {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['committees'] })
  return {
    create: useMutation({
      mutationFn: (body: { name_bn: string; name_en: string; purpose: CommitteePurpose }) =>
        apiFetch<Committee>(`${ROOT}/committees/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    update: useMutation({
      mutationFn: ({ id, ...body }: { id: string; is_active: boolean }) =>
        apiFetch<Committee>(`${ROOT}/committees/${id}/`, { method: 'PATCH', body }),
      onSuccess: done,
    }),
    addMember: useMutation({
      mutationFn: ({ id, ...body }: { id: string; user: string; role: SeatRole }) =>
        apiFetch<Committee>(`${ROOT}/committees/${id}/members/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    endMember: useMutation({
      mutationFn: ({ id, seat }: { id: string; seat: string }) =>
        apiFetch<Committee>(`${ROOT}/committees/${id}/members/${seat}/end/`, { method: 'POST' }),
      onSuccess: done,
    }),
  }
}

export function useRoundActions(id: string) {
  const qc = useQueryClient()
  const done = () => refreshLicenceWork(qc)
  const post = (name: string, body?: unknown) =>
    apiFetch<CommitteeRoundDetail>(`${ROOT}/committee-rounds/${id}/${name}/`, {
      method: 'POST',
      body,
    })
  return {
    vote: useMutation({
      mutationFn: (body: { choice: VoteChoice; remarks: string }) => post('vote', body),
      onSuccess: done,
    }),
    decide: useMutation({
      mutationFn: (body: { decision: VoteChoice; remarks: string; quota: number | null }) =>
        post('decide', body),
      onSuccess: done,
    }),
    outcome: useMutation({
      mutationFn: (status: 'DONE' | 'MISSED') => post('visit-outcome', { status }),
      onSuccess: done,
    }),
    visit: useMutation({
      mutationFn: (body: {
        date: string
        start_time: string | null
        location: string
        reason: string
      }) => post('visit', body),
      onSuccess: done,
    }),
    attach: useMutation({
      mutationFn: (file: string) => post('attachments', { file }),
      onSuccess: done,
    }),
    close: useMutation({ mutationFn: () => post('close'), onSuccess: done }),
  }
}

export async function openMinutes(id: string): Promise<void> {
  const { url } = await apiFetch<FileUrl>(`${ROOT}/committee-rounds/${id}/minutes/`)
  window.open(url, '_blank', 'noopener')
}

export async function openRoundFile(fileId: string): Promise<void> {
  const { url } = await apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
  window.open(url, '_blank', 'noopener')
}
