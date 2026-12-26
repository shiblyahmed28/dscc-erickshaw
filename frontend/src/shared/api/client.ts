import { actAsHeaders } from './actAs'
import { ApiError, apiErrorFromBody, type ApiErrorBody } from './errors'

const BASE = import.meta.env.VITE_API_BASE ?? '/api/v1'
export const DEFAULT_TIMEOUT_MS = 15_000

type TokenGetter = () => string | null | Promise<string | null>
let tokenGetter: TokenGetter = () => null

/** Hook for P0.4: the auth layer registers a function returning the access token. No-op now. */
export function setAuthTokenGetter(fn: TokenGetter): void {
  tokenGetter = fn
}

type UnauthorizedHandler = () => Promise<string | null>
let unauthorizedHandler: UnauthorizedHandler | null = null

/**
 * Called once per request when the API answers 401: should renew the token silently and return
 * the new access token (or null / throw to give up, e.g. after redirecting to the login page).
 */
export function setUnauthorizedHandler(fn: UnauthorizedHandler | null): void {
  unauthorizedHandler = fn
}

/** Current access token (or null): used by the XHR upload, which cannot go through fetch. */
export async function getAuthToken(): Promise<string | null> {
  return tokenGetter()
}

export function apiUrl(path: string): string {
  return buildUrl(path)
}

export function newRequestId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export interface ApiInit extends Omit<RequestInit, 'body'> {
  /** Serialised as JSON unless it is FormData. */
  body?: unknown
  timeoutMs?: number
}

function buildUrl(path: string): string {
  if (/^https?:\/\//.test(path)) return path
  return `${BASE.replace(/\/$/, '')}/${path.replace(/^\//, '')}`
}

async function parseError(res: Response, requestId: string): Promise<ApiError> {
  let body: ApiErrorBody | null = null
  try {
    body = (await res.json()) as ApiErrorBody
  } catch {
    /* non-JSON error (proxy page, 502, ...) */
  }
  return apiErrorFromBody(res.status, body, {
    requestId: res.headers.get('X-Request-ID') ?? requestId,
    statusText: res.statusText,
  })
}

export async function apiFetch<T>(path: string, init: ApiInit = {}): Promise<T> {
  return request<T>(path, init, true)
}

const NID_LENGTHS = new Set([10, 13, 17])
const SEARCH_PARAMS = ['q', 'search']
const NID_PARAMS = new Set(['nid', 'nid_number', 'national_id'])
/** Routes with their own NID check (a mobile of NID length passes there; backend `OWN_GUARD`). */
const OWN_GUARD = ['/iam/citizen-accounts/']

function looksLikeNidValue(value: string): boolean {
  const ascii = value.replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d)))
  const digits = ascii.trim().replace(/[\s-]/g, '')
  return /^\d+$/.test(digits) && NID_LENGTHS.has(digits.length)
}

/** Rule 2: a NID never travels in a URL. A request whose search text is a NID is refused here,
 * before it is sent, with the backend's own code (`core/nid_guard.py` refuses it there too). */
export function nidInUrl(path: string): boolean {
  const at = path.indexOf('?')
  if (at < 0) return false
  const route = path.slice(0, at)
  if (OWN_GUARD.some((p) => route.includes(p))) return false
  const params = new URLSearchParams(path.slice(at + 1))
  for (const [name, value] of params) {
    if (NID_PARAMS.has(name.toLowerCase())) return true
    if (SEARCH_PARAMS.includes(name) && looksLikeNidValue(value)) return true
  }
  return false
}

async function request<T>(path: string, init: ApiInit, allowRenew: boolean): Promise<T> {
  const { body, timeoutMs = DEFAULT_TIMEOUT_MS, headers, signal, ...rest } = init
  const requestId = newRequestId()
  if (nidInUrl(path)) {
    throw new ApiError({
      status: 422,
      type: 'business_rule',
      code: 'SEARCH_NID_USE_POST',
      messageBn: 'এই ঘরে পুরো এনআইডি দিয়ে খোঁজা যায় না। উপরের “সর্বত্র অনুসন্ধান” (Ctrl K) ব্যবহার করুন।',
      messageEn: 'This box cannot search a full national ID. Use the search at the top (Ctrl K).',
      requestId,
    })
  }
  const h = new Headers(headers)
  h.set('Accept', 'application/json')
  h.set('X-Request-ID', requestId)
  // the language of the screen, not the browser's: a field with one name comes in this one
  h.set('Accept-Language', document.documentElement.lang || 'bn')
  const token = await tokenGetter()
  if (token) h.set('Authorization', `Bearer ${token}`)
  for (const [name, value] of Object.entries(actAsHeaders(path))) h.set(name, value)

  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) {
    h.set('Content-Type', 'application/json')
    payload = JSON.stringify(body)
  }

  const timeout = new AbortController()
  const timer = setTimeout(() => timeout.abort(), timeoutMs)
  const onAbort = () => timeout.abort()
  signal?.addEventListener('abort', onAbort)

  try {
    const res = await fetch(buildUrl(path), {
      ...rest,
      headers: h,
      body: payload ?? null,
      signal: timeout.signal,
    })
    if (res.status === 401 && allowRenew && token && unauthorizedHandler) {
      const renewed = await unauthorizedHandler().catch(() => null)
      if (renewed) {
        clearTimeout(timer)
        signal?.removeEventListener('abort', onAbort)
        return request<T>(path, init, false)
      }
    }
    if (!res.ok) throw await parseError(res, requestId)
    if (res.status === 204) return undefined as T
    return (await res.json()) as T
  } catch (e) {
    if (e instanceof ApiError) throw e
    const timedOut = timeout.signal.aborted && !signal?.aborted
    throw new ApiError({
      status: 0,
      type: 'network',
      code: timedOut ? 'TIMEOUT' : 'NETWORK_ERROR',
      messageBn: '',
      messageEn: timedOut ? 'Request timed out' : 'Network error',
      requestId,
    })
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', onAbort)
  }
}
