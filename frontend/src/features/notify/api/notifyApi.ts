import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useContext } from 'react'
import { AuthContext } from 'react-oidc-context'
import { apiFetch } from '@/shared/api/client'
import type {
  Channel,
  EventRule,
  Inbox,
  LogRow,
  Matrix,
  Meta,
  NotifyTemplate,
  Paginated,
  Portal,
  Preview,
  SmsLogFilters,
  SmsLogRow,
  SmsOutboxRow,
} from '../types'
import { SMS_LOG_PAGE_SIZE } from '../types'

const base = (portal: Portal) => (portal === 'citizen' ? '/citizen/notifications' : '/notify/me')

/** The bell polls the unread count once a minute (no websockets yet). */
export const POLL_MS = 60_000

export function useInbox(
  portal: Portal,
  opts: { unread?: boolean; limit?: number; poll?: boolean } = {},
) {
  const { unread = false, limit = 10, poll = false } = opts
  // a signed-out visitor sees the bell too: it asks nothing until there is someone to ask for
  const signedOut = useContext(AuthContext)?.isAuthenticated === false
  return useQuery({
    queryKey: ['notify', portal, 'inbox', { unread, limit }],
    enabled: !signedOut,
    queryFn: () => apiFetch<Inbox>(`${base(portal)}/?limit=${limit}${unread ? '&unread=1' : ''}`),
    refetchInterval: poll ? POLL_MS : false,
  })
}

export function useMarkRead(portal: Portal) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<{ unread: number }>(`${base(portal)}/${id}/read/`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notify', portal] }),
  })
}

export function useMarkAllRead(portal: Portal) {
  const qc = useQueryClient()
  const path = portal === 'citizen' ? '/citizen/notifications/all/read/' : '/notify/me/read-all/'
  return useMutation({
    mutationFn: () => apiFetch<{ unread: number }>(path, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notify', portal] }),
  })
}

const ROOT = '/notify'

export function useMeta() {
  return useQuery({ queryKey: ['notify', 'meta'], queryFn: () => apiFetch<Meta>(`${ROOT}/meta/`) })
}

export function useTemplates() {
  return useQuery({
    queryKey: ['notify', 'templates'],
    queryFn: () => apiFetch<NotifyTemplate[]>(`${ROOT}/templates/`),
  })
}

export function useSaveTemplate() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (t: Partial<NotifyTemplate> & { id?: string }) =>
      t.id
        ? apiFetch<NotifyTemplate>(`${ROOT}/templates/${t.id}/`, { method: 'PATCH', body: t })
        : apiFetch<NotifyTemplate>(`${ROOT}/templates/`, { method: 'POST', body: t }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notify', 'templates'] }),
  })
}

export function usePreview() {
  return useMutation({
    mutationFn: (b: {
      event_code: string
      channel: string
      lang: 'bn' | 'en'
      subject: string
      body: string
    }) => apiFetch<Preview>(`${ROOT}/templates/preview/`, { method: 'POST', body: b }),
  })
}

export function useRules() {
  return useQuery({
    queryKey: ['notify', 'rules'],
    queryFn: () => apiFetch<EventRule[]>(`${ROOT}/event-rules/`),
  })
}

export function useSaveRule() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (r: Partial<EventRule> & { id?: string }) =>
      r.id
        ? apiFetch<EventRule>(`${ROOT}/event-rules/${r.id}/`, { method: 'PATCH', body: r })
        : apiFetch<EventRule>(`${ROOT}/event-rules/`, { method: 'POST', body: r }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notify', 'rules'] }),
  })
}

export interface LogFilters {
  event_code: string
  channel: string
  status: string
  recipient: string
}
export const EMPTY_LOG: LogFilters = { event_code: '', channel: '', status: '', recipient: '' }

export function useLog(filters: LogFilters, page = 1) {
  const p = new URLSearchParams({ page: String(page) })
  for (const [k, v] of Object.entries(filters)) if (v.trim()) p.set(k, v.trim())
  return useQuery({
    queryKey: ['notify', 'log', filters, page],
    queryFn: () => apiFetch<{ count: number; results: LogRow[] }>(`${ROOT}/messages/?${p}`),
    placeholderData: keepPreviousData,
  })
}

export function useResend() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<LogRow>(`${ROOT}/messages/${id}/resend/`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notify', 'log'] }),
  })
}

export function useMatrix() {
  return useQuery({
    queryKey: ['notify', 'matrix'],
    queryFn: () => apiFetch<Matrix>(`${ROOT}/matrix/`),
  })
}

export function useSetCell() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { event_code: string; audience: string; channels: Channel[] }) =>
      apiFetch<{ rule_id: string; channels: Channel[] }>(`${ROOT}/matrix/cell/`, {
        method: 'PUT',
        body: b,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['notify', 'matrix'] })
      void qc.invalidateQueries({ queryKey: ['notify', 'rules'] })
      void qc.invalidateQueries({ queryKey: ['notify', 'templates'] })
    },
  })
}

/** What the mock SMS provider "sent" (development and demos only). */
export function useSmsOutbox() {
  return useQuery({
    queryKey: ['notify', 'sms-outbox'],
    queryFn: () => apiFetch<{ results: SmsOutboxRow[] }>(`${ROOT}/dev/sms-outbox/`),
    retry: false,
  })
}

/** The SMS log (X8.2): every text message the system sent or tried to send. */
export function useSmsLog(filters: SmsLogFilters, page: number) {
  const p = new URLSearchParams({ page: String(page), page_size: String(SMS_LOG_PAGE_SIZE) })
  for (const [k, v] of Object.entries(filters)) if (v.trim()) p.set(k, v.trim())
  return useQuery({
    queryKey: ['notify', 'sms-log', filters, page],
    queryFn: () => apiFetch<Paginated<SmsLogRow>>(`${ROOT}/sms-messages/?${p.toString()}`),
    placeholderData: keepPreviousData,
  })
}
