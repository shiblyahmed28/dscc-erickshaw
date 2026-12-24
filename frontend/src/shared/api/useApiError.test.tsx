import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import errors from '@/locales/bn/errors.json'
import { apiErrorFromBody } from './errors'
import { useApiError } from './useApiError'

describe('useApiError', () => {
  it('never shows the proxy its own words while the server restarts', () => {
    const { result } = renderHook(() => useApiError())
    const gateway = apiErrorFromBody(502, null, { requestId: 'r', statusText: 'Bad Gateway' })
    expect(result.current(gateway)).toBe(errors.unavailable)
  })

  it('keeps the message the API itself sends', () => {
    const { result } = renderHook(() => useApiError())
    const own = apiErrorFromBody(
      503,
      { type: 'server', code: 'X', message_bn: 'নিজের বার্তা', message_en: 'own' } as never,
      { requestId: 'r' },
    )
    expect(result.current(own)).toBe('নিজের বার্তা')
  })
})
