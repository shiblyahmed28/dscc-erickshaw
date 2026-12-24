import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { expect, it, vi } from 'vitest'
import { useWaiveCycle } from './api/financeApi'

vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: vi.fn(() => Promise.resolve({})),
}))

it('a waived year refreshes the vehicle profile that shows it', async () => {
  const qc = new QueryClient()
  const key = ['fleet', 'profile', 'vehicle', 'v1']
  qc.setQueryData(key, {})
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={qc}>{children}</QueryClientProvider>
  )
  const { result } = renderHook(() => useWaiveCycle(), { wrapper })
  result.current.mutate({ id: 'c1', reason: 'r' })
  await waitFor(() => expect(qc.getQueryState(key)?.isInvalidated).toBe(true))
})
