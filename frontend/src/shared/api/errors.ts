/** Error envelope from docs/API.md §1 (backend: apps/core/exceptions.py). */
export interface ApiErrorBody {
  type?: string
  code?: string
  message_bn?: string
  message_en?: string
  errors?: Record<string, unknown>
  request_id?: string
}

export class ApiError extends Error {
  readonly status: number
  readonly type: string
  readonly code: string
  readonly messageBn: string
  readonly messageEn: string
  readonly errors: Record<string, unknown> | undefined
  readonly requestId: string | undefined

  constructor(init: {
    status: number
    type: string
    code: string
    messageBn: string
    messageEn: string
    errors?: Record<string, unknown> | undefined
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
    this.requestId = init.requestId
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError
}
