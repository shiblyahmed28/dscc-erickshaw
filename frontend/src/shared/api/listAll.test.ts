import { beforeEach, describe, expect, it, vi } from 'vitest'
import { listAll } from './listAll'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const rows = (n: number) => Array.from({ length: n }, (_, i) => i)

beforeEach(() => mocks.apiFetch.mockReset())

describe('listAll', () => {
  it('follows every page', async () => {
    mocks.apiFetch
      .mockResolvedValueOnce({ results: rows(100), count: 130 })
      .mockResolvedValueOnce({ results: rows(30), count: 130 })
    expect(await listAll('/x/', new URLSearchParams({ a: '1' }))).toHaveLength(130)
    expect(mocks.apiFetch.mock.calls.map(([p]) => p)).toEqual([
      '/x/?a=1&page_size=100&page=1',
      '/x/?a=1&page_size=100&page=2',
    ])
  })

  it('stops after a short page, also without a count', async () => {
    mocks.apiFetch.mockResolvedValue({ results: rows(2) })
    expect(await listAll('/x/')).toHaveLength(2)
    expect(mocks.apiFetch).toHaveBeenCalledTimes(1)
  })
})
