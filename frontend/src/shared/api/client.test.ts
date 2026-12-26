import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiFetch, setAuthTokenGetter, setUnauthorizedHandler } from './client'
import { ApiError } from './errors'

function mockFetch(impl: (url: string, init: RequestInit) => Promise<Response>) {
  vi.stubGlobal('fetch', vi.fn(impl))
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  setAuthTokenGetter(() => null)
  setUnauthorizedHandler(null)
})

describe('apiFetch', () => {
  it('asks in the language of the screen, not of the browser (B-123)', async () => {
    mockFetch(async () => new Response('{}', { status: 200 }))
    const before = document.documentElement.lang
    document.documentElement.lang = 'en'
    await apiFetch('/health/live/')
    document.documentElement.lang = before
    const [, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(new Headers(init.headers).get('Accept-Language')).toBe('en')
  })

  it('returns parsed JSON and sends X-Request-ID', async () => {
    mockFetch(async () => new Response(JSON.stringify({ status: 'ok' }), { status: 200 }))
    await expect(apiFetch('/health/live/')).resolves.toEqual({ status: 'ok' })
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/v1/health/live/')
    expect(new Headers(init.headers).get('X-Request-ID')).toMatch(/.+/)
  })

  it('serialises JSON bodies and adds the bearer token when one is set', async () => {
    setAuthTokenGetter(() => 'tok-123')
    mockFetch(async () => new Response('{}', { status: 200 }))
    await apiFetch('/x/', { method: 'POST', body: { a: 1 } })
    const init = vi.mocked(fetch).mock.calls[0]?.[1] as RequestInit
    const h = new Headers(init.headers)
    expect(init.body).toBe('{"a":1}')
    expect(h.get('Content-Type')).toBe('application/json')
    expect(h.get('Authorization')).toBe('Bearer tok-123')
  })

  it('parses the backend error envelope into ApiError', async () => {
    const envelope = {
      type: 'not_found',
      code: 'not_found',
      message_bn: 'পাওয়া যায়নি',
      message_en: 'Not found',
      request_id: 'rid-1',
    }
    mockFetch(async () => new Response(JSON.stringify(envelope), { status: 404 }))
    const err = await apiFetch('/nope/').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({
      status: 404,
      type: 'not_found',
      code: 'not_found',
      messageBn: 'পাওয়া যায়নি',
      messageEn: 'Not found',
      requestId: 'rid-1',
    })
  })

  it('keeps validation errors', async () => {
    const body = {
      type: 'validation',
      code: 'validation',
      message_bn: 'ক',
      message_en: 'b',
      errors: { name: ['required'] },
    }
    mockFetch(async () => new Response(JSON.stringify(body), { status: 400 }))
    const err = (await apiFetch('/v/').catch((e: unknown) => e)) as ApiError
    expect(err.errors).toEqual({ name: ['required'] })
  })

  it('handles non-JSON error bodies', async () => {
    mockFetch(
      async () =>
        new Response('<html>Bad gateway</html>', { status: 502, statusText: 'Bad Gateway' }),
    )
    const err = (await apiFetch('/x/').catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(502)
    expect(err.type).toBe('server')
    expect(err.code).toBe('HTTP_502')
    expect(err.requestId).toBeTruthy()
  })

  it('maps network failures and timeouts', async () => {
    mockFetch(async () => {
      throw new TypeError('failed to fetch')
    })
    const net = (await apiFetch('/x/').catch((e: unknown) => e)) as ApiError
    expect(net).toMatchObject({ status: 0, type: 'network', code: 'NETWORK_ERROR' })

    mockFetch(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener('abort', () =>
            reject(new DOMException('aborted', 'AbortError')),
          )
        }),
    )
    const timeout = (await apiFetch('/slow/', { timeoutMs: 10 }).catch(
      (e: unknown) => e,
    )) as ApiError
    expect(timeout).toMatchObject({ type: 'network', code: 'TIMEOUT' })
  })

  it('returns undefined for 204', async () => {
    mockFetch(async () => new Response(null, { status: 204 }))
    await expect(apiFetch('/x/', { method: 'DELETE' })).resolves.toBeUndefined()
  })

  it('renews once on 401 and retries with the new token; gives up when renewal fails', async () => {
    let token = 'old'
    setAuthTokenGetter(() => token)
    setUnauthorizedHandler(async () => {
      token = 'new'
      return token
    })
    mockFetch(async (_url, init) => {
      const auth = new Headers(init.headers).get('Authorization')
      return auth === 'Bearer new'
        ? new Response('{"ok":true}', { status: 200 })
        : new Response('{"type":"permission","code":"not_authenticated"}', { status: 401 })
    })
    await expect(apiFetch('/iam/me/')).resolves.toEqual({ ok: true })
    expect(fetch).toHaveBeenCalledTimes(2)

    token = 'old'
    setUnauthorizedHandler(async () => null)
    const err = (await apiFetch('/iam/me/').catch((e: unknown) => e)) as ApiError
    expect(err.status).toBe(401)
  })

  it('does not try to renew when no token was sent', async () => {
    const handler = vi.fn(async () => 'x')
    setUnauthorizedHandler(handler)
    mockFetch(async () => new Response('{"code":"not_authenticated"}', { status: 401 }))
    await apiFetch('/public/x/').catch(() => undefined)
    expect(handler).not.toHaveBeenCalled()
  })
})
