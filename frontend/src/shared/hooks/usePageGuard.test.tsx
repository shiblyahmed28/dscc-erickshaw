import { renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { usePageGuard } from './usePageGuard'

const error = (status: number) =>
  new ApiError({ status, type: 'x', code: 'x', messageBn: '', messageEn: '' })

describe('usePageGuard', () => {
  it('steps back when the page is gone, and leaves every other answer alone', () => {
    const setPage = vi.fn()
    const run = (e: unknown, page: number) => renderHook(() => usePageGuard(e, page, setPage))
    run(null, 3)
    run(error(500), 3)
    run(error(404), 1)
    expect(setPage).not.toHaveBeenCalled()
    run(error(404), 3)
    expect(setPage).toHaveBeenCalledExactlyOnceWith(2)
  })
})
