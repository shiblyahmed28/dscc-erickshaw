/** Error envelope from docs/API.md §1 (backend: apps/core/exceptions.py). */
export interface ApiErrorBody {
  type?: string
  code?: string
  message_bn?: string
  message_en?: string
  errors?: Record<string, unknown>
  /** Extra machine-readable details (e.g. the existing person on a 409). */
  data?: Record<string, unknown>
  request_id?: string
}

export class ApiError extends Error {
  readonly status: number
  readonly type: string
  readonly code: string
  readonly messageBn: string
  readonly messageEn: string
  readonly errors: Record<string, unknown> | undefined
  readonly data: Record<string, unknown> | undefined
  readonly requestId: string | undefined

  constructor(init: {
    status: number
    type: string
    code: string
    messageBn: string
    messageEn: string
    errors?: Record<string, unknown> | undefined
    data?: Record<string, unknown> | undefined
    requestId?: string | undefined
  }) {
    super(init.messageEn || init.code)
    this.name = 'ApiError'
    this.status = init.status
    this.type = init.type
    this.code = init.code
    this.messageBn = init.messageBn
    this.messageEn = init.messageEn
    this.errors = init.errors
    this.data = init.data
    this.requestId = init.requestId
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError
}

/** Builds an ApiError from a parsed error body (or null for non-JSON responses). */
export function apiErrorFromBody(
  status: number,
  body: ApiErrorBody | null,
  fallback: { requestId: string; statusText?: string },
): ApiError {
  return new ApiError({
    status,
    type: body?.type ?? (status >= 500 ? 'server' : 'unknown'),
    code: body?.code ?? `HTTP_${status}`,
    messageBn: body?.message_bn ?? '',
    messageEn: body?.message_en ?? fallback.statusText ?? '',
    errors: body?.errors,
    data: body?.data,
    requestId: body?.request_id ?? fallback.requestId,
  })
}
