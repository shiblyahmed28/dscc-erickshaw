import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { setAuthTokenGetter } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { uploadFile } from './upload'

class FakeXhr {
  static last: FakeXhr
  method = ''
  url = ''
  headers: Record<string, string> = {}
  body: FormData | null = null
  status = 0
  statusText = ''
  responseText = ''
  timeout = 0
  upload: { onprogress: ((e: ProgressEventInit) => void) | null } = { onprogress: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  ontimeout: (() => void) | null = null
  onabort: (() => void) | null = null
  constructor() {
    FakeXhr.last = this
  }
  open(method: string, url: string) {
    this.method = method
    this.url = url
  }
  setRequestHeader(k: string, v: string) {
    this.headers[k] = v
  }
  send(body: FormData) {
    this.body = body
  }
  abort() {
    this.onabort?.()
  }
  respond(status: number, body: unknown) {
    this.status = status
    this.responseText = typeof body === 'string' ? body : JSON.stringify(body)
    this.onload?.()
  }
}

const pdf = () => new File([new Uint8Array(10)], 'a.pdf', { type: 'application/pdf' })

beforeEach(() => vi.stubGlobal('XMLHttpRequest', FakeXhr))
afterEach(() => {
  vi.unstubAllGlobals()
  setAuthTokenGetter(() => null)
})

describe('uploadFile', () => {
  it('posts multipart with the bearer token and resolves with the metadata', async () => {
    setAuthTokenGetter(() => 'tok-1')
    const progress = vi.fn()
    const done = uploadFile({ file: pdf(), purpose: 'PERSON_DOC', onProgress: progress })
    await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
    const xhr = FakeXhr.last
    expect(xhr.method).toBe('POST')
    expect(xhr.url).toBe('/api/v1/core/files/')
    expect(xhr.headers['Authorization']).toBe('Bearer tok-1')
    expect(xhr.headers['X-Request-ID']).toBeTruthy()
    expect(xhr.body?.get('purpose')).toBe('PERSON_DOC')
    expect((xhr.body?.get('file') as File).name).toBe('a.pdf')

    xhr.upload.onprogress?.({ lengthComputable: true, loaded: 5, total: 10 })
    expect(progress).toHaveBeenLastCalledWith(0.5)
    xhr.respond(201, { id: 'f1', sha256: 'ab'.repeat(32) })
    await expect(done).resolves.toMatchObject({ id: 'f1' })
    expect(progress).toHaveBeenLastCalledWith(1)
  })

  it('omits the Authorization header when there is no token', async () => {
    const done = uploadFile({ file: pdf(), purpose: 'OTHER' })
    await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
    expect(FakeXhr.last.headers['Authorization']).toBeUndefined()
    FakeXhr.last.respond(201, {})
    await done
  })

  it('turns the error envelope into an ApiError with both messages', async () => {
    const done = uploadFile({ file: pdf(), purpose: 'PERSON_DOC' })
    await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
    FakeXhr.last.respond(422, {
      type: 'business_rule',
      code: 'FILE_TYPE_NOT_ALLOWED',
      message_bn: 'বাংলা',
      message_en: 'English',
      request_id: 'rid-1',
    })
    const err = (await done.catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({
      status: 422,
      code: 'FILE_TYPE_NOT_ALLOWED',
      messageBn: 'বাংলা',
      requestId: 'rid-1',
    })
  })

  it('handles non-JSON errors, network errors, timeouts and aborts', async () => {
    let done = uploadFile({ file: pdf(), purpose: 'OTHER' })
    await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
    FakeXhr.last.respond(502, '<html>bad gateway</html>')
    expect(((await done.catch((e: unknown) => e)) as ApiError).status).toBe(502)

    for (const [handler, code] of [
      ['onerror', 'NETWORK_ERROR'],
      ['ontimeout', 'TIMEOUT'],
    ] as const) {
      done = uploadFile({ file: pdf(), purpose: 'OTHER' })
      await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
      FakeXhr.last[handler]?.()
      expect(((await done.catch((e: unknown) => e)) as ApiError).code).toBe(code)
    }

    const controller = new AbortController()
    done = uploadFile({ file: pdf(), purpose: 'OTHER', signal: controller.signal })
    await vi.waitFor(() => expect(FakeXhr.last?.body).not.toBeNull())
    controller.abort()
    expect(((await done.catch((e: unknown) => e)) as ApiError).code).toBe('ABORTED')
  })
})
