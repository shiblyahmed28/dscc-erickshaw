import { renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Providers } from '@/test/utils'
import { useFileUrl } from './useFileUrl'

afterEach(() => vi.unstubAllGlobals())

const wrapper = ({ children }: { children: React.ReactNode }) => <Providers>{children}</Providers>

describe('useFileUrl', () => {
  it('fetches the presigned link', async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ url: 'http://x/y', expires_at: '2026-01-01T00:00:00Z' })),
    )
    vi.stubGlobal('fetch', fetchMock)
    const { result } = renderHook(() => useFileUrl('abc'), { wrapper })
    await waitFor(() => expect(result.current.data?.url).toBe('http://x/y'))
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe('/api/v1/core/files/abc/url/')
  })

  it('does nothing without an id or while disabled', async () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderHook(() => useFileUrl(undefined), { wrapper })
    renderHook(() => useFileUrl('abc', { enabled: false }), { wrapper })
    await new Promise((r) => setTimeout(r, 30))
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
