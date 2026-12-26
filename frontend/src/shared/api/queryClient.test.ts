import { describe, expect, it, vi } from 'vitest'
import { createQueryClient, refetchOnLanguageChange } from './queryClient'

describe('refetchOnLanguageChange', () => {
  it('asks again when the language changes, not when only the city is announced', () => {
    const client = createQueryClient()
    const again = vi.spyOn(client, 'invalidateQueries').mockResolvedValue()
    let fire: (lng: string) => void = () => {}
    const off = vi.fn()
    const stop = refetchOnLanguageChange(client, {
      language: 'bn',
      on: (_event, listener) => {
        fire = listener
      },
      off,
    })
    fire('bn')
    expect(again).not.toHaveBeenCalled()
    fire('en')
    fire('en')
    expect(again).toHaveBeenCalledTimes(1)
    stop()
    expect(off).toHaveBeenCalled()
  })
})
