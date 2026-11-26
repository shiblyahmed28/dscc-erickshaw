import { apiUrl, getAuthToken, newRequestId } from '@/shared/api/client'
import { actAsHeaders } from '@/shared/api/actAs'
import { apiErrorFromBody, ApiError, type ApiErrorBody } from '@/shared/api/errors'
import type { FilePurpose } from './validation'

export interface UploadedFile {
  id: string
  original_name: string
  mime_type: string
  size_bytes: number
  sha256: string
  purpose: FilePurpose
}

/**
 * POST /core/files/ with upload progress. fetch cannot report upload progress, so this uses
 * XMLHttpRequest with the same bearer token and request id as the fetch client.
 */
export async function uploadFile(opts: {
  file: File
  purpose: FilePurpose
  onProgress?: (fraction: number) => void
  signal?: AbortSignal
  /** Defaults to `/core/files/`; the Citizen Portal uploads through `/citizen/files/`. */
  endpoint?: string
}): Promise<UploadedFile> {
  const token = await getAuthToken()
  const requestId = newRequestId()
  const form = new FormData()
  form.append('file', opts.file)
  form.append('purpose', opts.purpose)

  return new Promise<UploadedFile>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', apiUrl(opts.endpoint ?? '/core/files/'))
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('X-Request-ID', requestId)
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    for (const [name, value] of Object.entries(actAsHeaders(opts.endpoint ?? '/core/files/')))
      xhr.setRequestHeader(name, value)
    xhr.timeout = 60_000
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) opts.onProgress?.(e.loaded / e.total)
    }
    xhr.onload = () => {
      let body: unknown = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        /* non-JSON response */
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        opts.onProgress?.(1)
        resolve(body as UploadedFile)
      } else {
        reject(
          apiErrorFromBody(xhr.status, body as ApiErrorBody | null, {
            requestId,
            statusText: xhr.statusText,
          }),
        )
      }
    }
    const fail = (code: string, en: string) =>
      reject(
        new ApiError({
          status: 0,
          type: 'network',
          code,
          messageBn: '',
          messageEn: en,
          requestId,
        }),
      )
    xhr.onerror = () => fail('NETWORK_ERROR', 'Network error')
    xhr.ontimeout = () => fail('TIMEOUT', 'Request timed out')
    xhr.onabort = () => fail('ABORTED', 'Upload cancelled')
    opts.signal?.addEventListener('abort', () => xhr.abort())
    xhr.send(form)
  })
}
