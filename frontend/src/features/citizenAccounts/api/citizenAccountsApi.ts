import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'

/** The officer's citizen-account pages (X9.3): `/iam/citizen-accounts/`. */

export const PAGE_SIZE = 25
const BASE = '/iam/citizen-accounts'

export interface Paged<T> {
  count: number
  results: T[]
}

export interface AccountSummary {
  id: string
  name_bn: string
  name_en: string
  mobile: string
  email: string
  is_active: boolean
  person_linked: boolean
  link_verified: boolean
  source: 'SIGNUP' | 'COUNTER'
  created_at: string
  last_login: string | null
}

export interface PersonBlock {
  id: string
  name_bn: string
  name_en: string
  nid: string
  nid_verify_status: string
  date_of_birth: string
  present_address: string
  permanent_address: string
  mobile: string
  email: string
  photo_url: string
  link_verified: boolean
}

export interface AccountDetail extends AccountSummary {
  preferred_language: string
  username: string
  email_verified: boolean
  mobile_verified: boolean
  verified_by_officer: { at: string; by: string } | null
  keycloak: { available: boolean; linked: boolean; enabled?: boolean }
  person: PersonBlock | null
}

export interface AccountFilters {
  q: string
  nid: string
  status: '' | 'active' | 'locked' | 'unverified'
  source: '' | 'SIGNUP' | 'COUNTER'
  created_from: string
  created_to: string
}

export const EMPTY_FILTERS: AccountFilters = {
  q: '',
  nid: '',
  status: '',
  source: '',
  created_from: '',
  created_to: '',
}

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

/** Without a NID the list is a GET; with one the whole search is a POST, because a NID never
 * goes in a URL (hard rule 2). */
/** A pure 10, 13 or 17 digit text is a NID: it must never travel in a URL. */
export const looksLikeNid = (text: string) =>
  /^\d{10}$|^\d{13}$|^\d{17}$/.test(text.trim()) && !/^8801\d{9}$/.test(text.trim()) // 8801… is a mobile

/** A NID must not sit in a cache key (hard rule 2): each distinct NID search gets an opaque
 * number, kept in memory only, and the key carries that number. */
const nidTokens = new Map<string, number>()
function nidToken(nid: string): number {
  const found = nidTokens.get(nid)
  if (found !== undefined) return found
  const next = nidTokens.size + 1
  nidTokens.set(nid, next)
  return next
}

export function useAccounts(filters: AccountFilters, page: number) {
  const typed = filters.nid.trim() || (looksLikeNid(filters.q) ? filters.q.trim() : '')
  const keyFilters = {
    ...filters,
    nid: typed ? nidToken(typed) : '',
    q: looksLikeNid(filters.q) ? '' : filters.q,
  }
  return useQuery({
    queryKey: ['citizen-accounts', 'list', keyFilters, page],
    queryFn: () => {
      const { nid: typedNid, ...base } = filters
      // a NID typed into the free-text box is searched as a NID (POST), not sent in the address
      const nid = typedNid.trim() || (looksLikeNid(base.q) ? base.q.trim() : '')
      const rest = nid && looksLikeNid(base.q) ? { ...base, q: '' } : base
      const paging = qs({ page, page_size: PAGE_SIZE })
      if (nid) {
        return apiFetch<Paged<AccountSummary>>(`${BASE}/search/?${paging}`, {
          method: 'POST',
          body: { ...rest, nid },
        })
      }
      return apiFetch<Paged<AccountSummary>>(
        `${BASE}/?${qs({ ...rest, page, page_size: PAGE_SIZE })}`,
      )
    },
    placeholderData: keepPreviousData,
  })
}

export function useAccount(id: string | undefined) {
  return useQuery({
    queryKey: ['citizen-accounts', 'one', id],
    queryFn: () => apiFetch<AccountDetail>(`${BASE}/${id}/`),
    enabled: !!id,
  })
}

export type TabKey =
  | 'applications'
  | 'licences'
  | 'vehicles'
  | 'invoices'
  | 'payments'
  | 'cases'
  | 'messages'
  | 'sms'
  | 'history'

/** One tab's rows; each tab is its own paged endpoint, read only when the tab is open. */
export function useTab<T>(id: string, tab: TabKey, page: number, enabled: boolean) {
  return useQuery({
    queryKey: ['citizen-accounts', 'tab', id, tab, page],
    queryFn: () =>
      apiFetch<Paged<T> & { dues?: Record<string, string | number> }>(
        `${BASE}/${id}/${tab}/?${qs({ page, page_size: PAGE_SIZE })}`,
      ),
    enabled,
    placeholderData: keepPreviousData,
  })
}

/** Downloads the filtered list as a CSV file (the server audits the export). */
export async function downloadAccountsCsv(f: AccountFilters): Promise<void> {
  // a NID is never sent in a URL: the export has no NID filter
  const rest = {
    q: looksLikeNid(f.q) ? '' : f.q,
    status: f.status,
    source: f.source,
    created_from: f.created_from,
    created_to: f.created_to,
  }
  const token = await getAuthToken()
  const res = await fetch(apiUrl(`${BASE}/export/?${qs(rest)}`), {
    headers: token
      ? { Authorization: `Bearer ${token}`, Accept: 'text/csv' }
      : { Accept: 'text/csv' },
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = 'citizen-accounts.csv'
  a.click()
  URL.revokeObjectURL(url)
}

// ------------------------------------------------------------------ the actions

function useAction<B, R>(id: string, path: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: B) =>
      apiFetch<R>(`${BASE}/${id}/${path}/`, { method: 'POST', body: body ?? {} }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['citizen-accounts'] }),
  })
}

export interface EditProfileBody {
  name_bn?: string
  name_en?: string
  present_address?: string
  date_of_birth?: string
}
export interface EditLoginBody {
  mobile?: string
  email?: string
  username?: string
  reason: string
}
export const useEditProfile = (id: string) =>
  useAction<EditProfileBody, AccountDetail>(id, 'edit-profile')
export const useEditLogin = (id: string) =>
  useAction<EditLoginBody, AccountDetail>(id, 'edit-login')
export const useResetLink = (id: string) =>
  useAction<{ channel: 'SMS' | 'EMAIL' }, { sent: boolean }>(id, 'reset-link')
export const useTemporaryPassword = (id: string) =>
  useAction<undefined, { temporary_password: string }>(id, 'temporary-password')
export const useLock = (id: string) => useAction<{ reason: string }, AccountDetail>(id, 'lock')
export const useUnlock = (id: string) => useAction<{ reason: string }, AccountDetail>(id, 'unlock')
export const useLogoutAll = (id: string) =>
  useAction<undefined, { logged_out: boolean }>(id, 'logout')
export const useRelink = (id: string) =>
  useAction<{ person_id: string; reason: string }, AccountDetail>(id, 'relink')
